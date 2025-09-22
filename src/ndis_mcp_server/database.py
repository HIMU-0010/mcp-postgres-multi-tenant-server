"""
Database connection and utilities for NDIS MCP Server.
Handles secure database connections, query execution, and result formatting.
"""

import asyncio
import asyncpg
from typing import Any, Dict, List, Optional, Union
from datetime import datetime, date
from decimal import Decimal
import logging

from .config import settings
from .security import TenantValidator, SQLValidator, QueryLimiter

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Manages database connections and query execution."""
    
    def __init__(self):
        self.query_limiter = QueryLimiter(settings.max_queries_per_minute)
        self._connection_pool: Optional[asyncpg.Pool] = None
    
    async def initialize_pool(self) -> None:
        """Initialize the connection pool."""
        if self._connection_pool is None:
            try:
                self._connection_pool = await asyncpg.create_pool(
                    settings.database_url,
                    min_size=1,
                    max_size=10,
                    timeout=settings.max_connection_timeout,
                    command_timeout=settings.max_query_timeout
                )
                logger.info("Database connection pool initialized")
            except Exception as e:
                logger.error(f"Failed to initialize database pool: {e}")
                raise
    
    async def close_pool(self) -> None:
        """Close the connection pool."""
        if self._connection_pool:
            await self._connection_pool.close()
            self._connection_pool = None
            logger.info("Database connection pool closed")
    
    async def ensure_initialized(self) -> None:
        """Ensure database pool is initialized (lazy initialization)."""
        if self._connection_pool is None:
            await self.initialize_pool()
    
    async def execute_read_only_query(
        self,
        sql: str,
        tenant_id: str,
        user_id: str,
        description: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Execute a read-only SQL query with comprehensive safety checks.
        
        Args:
            sql: SQL SELECT query to execute
            tenant_id: Tenant identifier for context
            user_id: User identifier for audit logging
            description: Optional description of query purpose
            
        Returns:
            Dictionary containing query results and metadata
            
        Raises:
            ValueError: If validation fails
            RuntimeError: If execution fails
        """
        # Ensure database is initialized
        await self.ensure_initialized()
        
        # Validate inputs
        error = TenantValidator.validate_tenant_id(tenant_id)
        if error:
            raise ValueError(f"Invalid tenant ID: {error}")
        
        error = SQLValidator.validate_read_only_query(sql)
        if error:
            raise ValueError(f"Invalid SQL query: {error}")
        
        error = SQLValidator.validate_tenant_context(sql, tenant_id)
        if error:
            raise ValueError(f"Tenant context error: {error}")
        
        # Check rate limiting
        error = self.query_limiter.check_rate_limit(tenant_id)
        if error:
            raise ValueError(f"Rate limit error: {error}")
        
        # Ensure pool is initialized
        await self.initialize_pool()
        
        start_time = datetime.now()
        
        try:
            async with self._connection_pool.acquire() as conn:
                # Set tenant context for Row Level Security
                tenant_context_sql = TenantValidator.create_tenant_context_sql(tenant_id)
                await conn.execute(tenant_context_sql)
                
                # Execute the main query
                logger.info(
                    f"Executing query for tenant {tenant_id}, user {user_id}: "
                    f"{SQLValidator.sanitize_query_for_logging(sql)}"
                )
                
                rows = await conn.fetch(sql)
                execution_time = (datetime.now() - start_time).total_seconds()
                
                # Convert results to JSON-serializable format
                results = self._format_query_results(rows)
                
                # Extract table references for auditing
                tables = SQLValidator.extract_table_references(sql)
                
                # Log successful execution
                logger.info(
                    f"Query executed successfully: {len(results)} rows, "
                    f"{execution_time:.3f}s, tables: {list(tables)}"
                )
                
                return {
                    "success": True,
                    "data": results,
                    "metadata": {
                        "sql_query": sql,
                        "description": description,
                        "row_count": len(results),
                        "execution_time_seconds": execution_time,
                        "tenant_id": tenant_id,
                        "user_id": user_id,
                        "tables_accessed": list(tables),
                        "query_complexity": QueryLimiter.estimate_query_complexity(sql),
                        "timestamp": start_time.isoformat(),
                        "server_version": settings.server_version
                    }
                }
                
        except asyncpg.PostgresError as e:
            execution_time = (datetime.now() - start_time).total_seconds()
            error_message = self._sanitize_database_error(str(e))
            
            logger.error(
                f"Database error for tenant {tenant_id}: {error_message} "
                f"(execution_time: {execution_time:.3f}s)"
            )
            
            raise RuntimeError(f"Database error: {error_message}")
            
        except Exception as e:
            execution_time = (datetime.now() - start_time).total_seconds()
            
            logger.error(
                f"Query execution failed for tenant {tenant_id}: {str(e)} "
                f"(execution_time: {execution_time:.3f}s)"
            )
            
            raise RuntimeError(f"Query execution failed: {str(e)}")
    
    def _format_query_results(self, rows: List[asyncpg.Record]) -> List[Dict[str, Any]]:
        """
        Format database query results for JSON serialization.
        
        Args:
            rows: Database query result rows
            
        Returns:
            List of dictionaries with JSON-serializable values
        """
        results = []
        
        for row in rows:
            row_dict = dict(row)
            
            # Handle special PostgreSQL types
            for key, value in row_dict.items():
                if value is None:
                    continue
                elif isinstance(value, (date, datetime)):
                    row_dict[key] = value.isoformat()
                elif isinstance(value, Decimal):
                    row_dict[key] = float(value)
                elif hasattr(value, '__float__'):  # Other numeric types
                    try:
                        row_dict[key] = float(value)
                    except (ValueError, TypeError):
                        row_dict[key] = str(value)
                elif isinstance(value, (list, tuple)):
                    # Handle arrays
                    row_dict[key] = [
                        item.isoformat() if isinstance(item, (date, datetime))
                        else float(item) if isinstance(item, Decimal)
                        else item
                        for item in value
                    ]
                elif hasattr(value, 'isoformat'):  # Other date-like objects
                    row_dict[key] = value.isoformat()
                # Keep strings, numbers, booleans as-is
            
            results.append(row_dict)
        
        return results
    
    def _sanitize_database_error(self, error_message: str) -> str:
        """
        Sanitize database error messages to avoid exposing sensitive information.
        
        Args:
            error_message: Raw database error message
            
        Returns:
            Sanitized error message safe for user display
        """
        error_lower = error_message.lower()
        
        # Map specific error types to user-friendly messages
        if "permission denied" in error_lower:
            return "Access denied for this operation"
        elif "relation" in error_lower and "does not exist" in error_lower:
            return "Requested data table not found"
        elif "column" in error_lower and "does not exist" in error_lower:
            return "Requested data column not found"
        elif "syntax error" in error_lower:
            return "Invalid SQL syntax"
        elif "connection" in error_lower:
            return "Database connection error"
        elif "timeout" in error_lower:
            return "Query execution timeout"
        elif "authentication" in error_lower:
            return "Database authentication failed"
        elif "too many" in error_lower and "connection" in error_lower:
            return "Database server busy, please try again"
        else:
            # Generic sanitization - remove potential sensitive info
            sanitized = error_message
            
            # Remove file paths
            import re
            sanitized = re.sub(r'/[^\s]*', '[PATH]', sanitized)
            sanitized = re.sub(r'C:\\[^\s]*', '[PATH]', sanitized)
            
            # Remove potential connection strings
            sanitized = re.sub(
                r'postgresql://[^\s]*',
                'postgresql://[REDACTED]',
                sanitized
            )
            
            # Limit length
            if len(sanitized) > 200:
                sanitized = sanitized[:200] + "..."
            
            return sanitized
    
    async def health_check(self) -> Dict[str, Any]:
        """
        Perform a health check on the database connection.
        
        Returns:
            Dictionary containing health status information
        """
        try:
            await self.initialize_pool()
            
            start_time = datetime.now()
            
            async with self._connection_pool.acquire() as conn:
                # Simple health check query
                result = await conn.fetchval("SELECT 1")
                
            execution_time = (datetime.now() - start_time).total_seconds()
            
            return {
                "healthy": True,
                "response_time_seconds": execution_time,
                "timestamp": start_time.isoformat(),
                "pool_size": self._connection_pool.get_size() if self._connection_pool else 0,
                "pool_max_size": self._connection_pool.get_max_size() if self._connection_pool else 0
            }
            
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
            return {
                "healthy": False,
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }


# Global database manager instance
db_manager = DatabaseManager()