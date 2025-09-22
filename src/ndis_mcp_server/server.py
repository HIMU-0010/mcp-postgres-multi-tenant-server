"""
Main FastMCP server implementation for NDIS database operations.
Provides Model Context Protocol compliant server using FastMCP framework.
"""

import asyncio
import logging
import sys
from typing import Any, List, Dict

from fastmcp import FastMCP
from fastmcp.exceptions import FastMCPError

from .config import settings, get_server_info
from .database import db_manager
from .security import SQLValidator, TenantValidator, QueryLimiter
from .schema_context import NDISSchemaContext

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper()),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stderr)
    ]
)

logger = logging.getLogger(__name__)

# Create FastMCP app instance
app = FastMCP(
    name=settings.server_name,
    version=settings.server_version
)

# Database initialization will be handled in tool calls on-demand


async def _execute_read_only_sql_query_impl(
    sql: str,
    tenant_id: str,
    user_id: str,
    description: str = None
) -> str:
    """
    Execute safe, read-only SQL queries against the NDIS database.
    
    This tool provides secure access to NDIS participant and service data
    with comprehensive safety validation, tenant isolation, and audit logging.
    Only SELECT statements are allowed.
    
    Args:
        sql: SQL SELECT query to execute. Must include tenant context
             (e.g., 'tenant_001.participants') and be read-only.
             Examples: 'SELECT COUNT(*) FROM tenant_001.participants WHERE status = 'active''
                      'SELECT p.name, s.service_type FROM tenant_001.participants p 
                       JOIN tenant_001.services s ON p.id = s.participant_id'
        tenant_id: Tenant identifier for multi-tenant isolation.
                  Must match the tenant context used in the SQL query.
                  Format: alphanumeric with underscores, e.g., 'tenant_001'
        user_id: User identifier for audit logging purposes.
                Used to track who executed the query.
        description: Optional human-readable description of what this query does
                    and why it's being executed. Helps with audit logging and debugging.
    
    Returns:
        Formatted query results with metadata
    """
    try:
        logger.info(f"SQL query request from user {user_id} for tenant {tenant_id}")
        
        # Execute the query using the database manager
        result = await db_manager.execute_read_only_query(
            sql=sql,
            tenant_id=tenant_id,
            user_id=user_id,
            description=description
        )
        
        # Format the response for user consumption
        if result["success"]:
            data = result["data"]
            metadata = result["metadata"]
            
            # Create a formatted response
            response_lines = []
            
            if description:
                response_lines.append(f"Query Description: {description}")
                response_lines.append("")
            
            response_lines.append(f"Query Results: {metadata['row_count']} rows returned")
            response_lines.append(f"Execution Time: {metadata['execution_time_seconds']:.3f} seconds")
            response_lines.append(f"Tables Accessed: {', '.join(metadata['tables_accessed'])}")
            response_lines.append("")
            
            if data:
                # Format the data as a readable table
                if len(data) <= 20:  # Show all rows for small results
                    response_lines.append("Results:")
                    response_lines.append("")
                    
                    # Get column headers
                    if data:
                        headers = list(data[0].keys())
                        response_lines.append(" | ".join(headers))
                        response_lines.append("-" * (len(" | ".join(headers))))
                        
                        # Add data rows
                        for row in data:
                            values = [str(row.get(header, "")) for header in headers]
                            response_lines.append(" | ".join(values))
                else:
                    # For large results, show sample and summary
                    response_lines.append("Sample Results (first 10 rows):")
                    response_lines.append("")
                    
                    if data:
                        headers = list(data[0].keys())
                        response_lines.append(" | ".join(headers))
                        response_lines.append("-" * (len(" | ".join(headers))))
                        
                        # Show first 10 rows
                        for row in data[:10]:
                            values = [str(row.get(header, "")) for header in headers]
                            response_lines.append(" | ".join(values))
                        
                        response_lines.append("")
                        response_lines.append(f"... and {len(data) - 10} more rows")
            else:
                response_lines.append("No results returned by the query.")
            
            response_lines.append("")
            response_lines.append("Query executed successfully.")
            
            return "\n".join(response_lines)
        else:
            return f"Query execution failed: {result.get('error', 'Unknown error')}"
            
    except ValueError as e:
        logger.warning(f"Query validation error: {e}")
        return f"Validation Error: {str(e)}"
        
    except RuntimeError as e:
        logger.error(f"Query execution error: {e}")
        return f"Execution Error: {str(e)}"
        
    except Exception as e:
        logger.error(f"Unexpected error in execute_read_only_sql_query: {e}")
        return f"Unexpected Error: {str(e)}"


@app.tool()
async def execute_read_only_sql_query(
    sql: str,
    tenant_id: str,
    user_id: str,
    description: str = None
) -> str:
    """
    Execute safe, read-only SQL queries against the NDIS database.
    
    IMPORTANT: Use get_database_schema_info first to understand table structure and relationships.
    
    Key points:
    - Always prefix tables with tenant_id (e.g., tenant_001.rosters)
    - Use 'service_date' not 'date' in rosters table
    - Join participants table for participant names
    - Use proper foreign keys (participant_id, employee_id)
    - Filter by status fields (participant_status='active', roster_status='completed')
    """
    return await _execute_read_only_sql_query_impl(sql, tenant_id, user_id, description)


async def _get_database_schema_info_impl(
    tenant_id: str,
    table_name: str = None,
    schema_type: str = "overview"
) -> str:
    """
    Get information about the available database schema, tables, and columns
    for a specific tenant. Helps users understand what data is available
    and how to structure their queries.
    
    Args:
        tenant_id: Tenant identifier to get schema information for
        table_name: Optional specific table name to get detailed information about.
                   If not provided, returns information about all available tables.
    
    Returns:
        Formatted schema information
    """
    try:
        logger.info(f"Enhanced schema info request for tenant {tenant_id}, table: {table_name or 'all'}, type: {schema_type}")
        
        # Get comprehensive schema context first
        context_info = NDISSchemaContext.get_context_by_type(tenant_id, schema_type)
        
        response_lines = [context_info]
        
        # If specific table requested, add detailed column information
        if table_name:
            response_lines.append("\n" + "=" * 60)
            response_lines.append(f"DETAILED COLUMNS for {tenant_id}.{table_name}:")
            response_lines.append("=" * 60)
            
            sql = f"""
            SELECT column_name, data_type, is_nullable, column_default, character_maximum_length
            FROM information_schema.columns 
            WHERE table_schema = '{tenant_id}' AND table_name = '{table_name}'
            ORDER BY ordinal_position
            """
            
            result = await db_manager.execute_read_only_query(
                sql=sql,
                tenant_id=tenant_id,
                user_id="system_schema_query",
                description=f"Schema details for {table_name}"
            )
            
            if result["success"] and result["data"]:
                for column in result["data"]:
                    nullable = "NULL" if column["is_nullable"] == "YES" else "NOT NULL"
                    max_length = f"({column['character_maximum_length']})" if column['character_maximum_length'] else ""
                    default = f" DEFAULT {column['column_default']}" if column['column_default'] else ""
                    
                    response_lines.append(
                        f"  {column['column_name']}: {column['data_type']}{max_length} {nullable}{default}"
                    )
            else:
                response_lines.append(f"ERROR: Table '{table_name}' not found in schema '{tenant_id}'")
        
        # If tables type requested, add all available tables
        if schema_type in ["tables", "full"]:
            response_lines.append("\n" + "=" * 60)
            response_lines.append(f"ALL AVAILABLE TABLES in {tenant_id}:")
            response_lines.append("=" * 60)
            
            sql = f"""
            SELECT table_name, table_type
            FROM information_schema.tables 
            WHERE table_schema = '{tenant_id}'
            ORDER BY table_name
            """
            
            result = await db_manager.execute_read_only_query(
                sql=sql,
                tenant_id=tenant_id,
                user_id="system_schema_query",
                description=f"All tables in {tenant_id}"
            )
            
            if result["success"] and result["data"]:
                for table in result["data"]:
                    response_lines.append(f"  {table['table_name']} ({table['table_type']})")
            else:
                response_lines.append(f"ERROR: No tables found in schema '{tenant_id}'")
        
        return "\n".join(response_lines)
        
    except Exception as e:
        logger.error(f"Error in enhanced get_database_schema_info: {e}")
        return f"ERROR: Error retrieving schema information: {str(e)}"


@app.tool()
async def get_database_schema_info(
    tenant_id: str,
    table_name: str = None,
    schema_type: str = "overview"
) -> str:
    """Get comprehensive NDIS database schema with relationships, examples, and business context."""
    return await _get_database_schema_info_impl(tenant_id, table_name, schema_type)


async def _validate_sql_query_impl(
    sql: str,
    tenant_id: str
) -> str:
    """
    Validate a SQL query for safety and compliance before execution.
    Checks for forbidden operations, proper tenant context, and potential security issues.
    Useful for testing queries before running them.
    
    Args:
        sql: SQL query to validate
        tenant_id: Tenant identifier for context validation
    
    Returns:
        Detailed validation results
    """
    try:
        logger.info(f"SQL validation request for tenant {tenant_id}")
        
        response_lines = []
        response_lines.append("SQL Query Validation Results")
        response_lines.append("=" * 35)
        response_lines.append("")
        
        # Validate tenant ID
        tenant_error = TenantValidator.validate_tenant_id(tenant_id)
        if tenant_error:
            response_lines.append("FAILED: Tenant ID Validation")
            response_lines.append(f"   Error: {tenant_error}")
            response_lines.append("")
        else:
            response_lines.append("PASSED: Tenant ID Validation")
            response_lines.append("")
        
        # Validate SQL for read-only operations
        sql_error = SQLValidator.validate_read_only_query(sql)
        if sql_error:
            response_lines.append("FAILED: SQL Safety Validation")
            response_lines.append(f"   Error: {sql_error}")
            response_lines.append("")
        else:
            response_lines.append("PASSED: SQL Safety Validation")
            response_lines.append("")
        
        # Validate tenant context
        context_error = SQLValidator.validate_tenant_context(sql, tenant_id)
        if context_error:
            response_lines.append("FAILED: Tenant Context Validation")
            response_lines.append(f"   Error: {context_error}")
            response_lines.append("")
        else:
            response_lines.append("PASSED: Tenant Context Validation")
            response_lines.append("")
        
        # Query analysis
        response_lines.append("Query Analysis:")
        complexity = QueryLimiter.estimate_query_complexity(sql)
        response_lines.append(f"  Complexity Score: {complexity}/10")
        
        tables = SQLValidator.extract_table_references(sql)
        if tables:
            response_lines.append(f"  Tables Referenced: {', '.join(tables)}")
        
        sanitized = SQLValidator.sanitize_query_for_logging(sql)
        response_lines.append(f"  Sanitized Query: {sanitized}")
        response_lines.append("")
        
        # Overall result
        if not tenant_error and not sql_error and not context_error:
            response_lines.append("SUCCESS: Overall Validation PASSED")
            response_lines.append("   This query is safe to execute.")
        else:
            response_lines.append("WARNING: Overall Validation FAILED")
            response_lines.append("   Please fix the errors above before executing.")
        
        return "\n".join(response_lines)
        
    except Exception as e:
        logger.error(f"Error in validate_sql_query: {e}")
        return f"Error validating query: {str(e)}"


@app.tool()
async def validate_sql_query(
    sql: str,
    tenant_id: str
) -> str:
    """Validate SQL query for safety and compliance."""
    return await _validate_sql_query_impl(sql, tenant_id)


async def setup_server():
    """Initialize the FastMCP server with database connections."""
    try:
        logger.info(f"Starting NDIS FastMCP Server v{settings.server_version}")
        
        # Initialize database connection
        await db_manager.initialize_pool()
        logger.info("Database connection pool initialized")
        
        # Perform health check
        health = await db_manager.health_check()
        if health["healthy"]:
            logger.info(f"Database health check passed (response time: {health['response_time_seconds']:.3f}s)")
        else:
            logger.error(f"Database health check failed: {health.get('error', 'Unknown error')}")
            raise RuntimeError("Database health check failed")
        
        logger.info("NDIS FastMCP Server initialized successfully")
        
    except Exception as e:
        logger.error(f"Server initialization error: {e}")
        raise


async def cleanup_server():
    """Cleanup server resources."""
    try:
        await db_manager.close_pool()
        logger.info("Database connection pool closed")
    except Exception as e:
        logger.error(f"Error during cleanup: {e}")


def create_server() -> FastMCP:
    """
    Create and configure a FastMCP server instance.
    
    Returns:
        Configured FastMCP app instance
    """
    return app


async def async_main():
    """Async main entry point for FastMCP server."""
    try:
        # Setup server
        await setup_server()
        
        # Run the FastMCP server
        await app.run()
        
    except KeyboardInterrupt:
        logger.info("Server shutdown requested by user")
    except Exception as e:
        logger.error(f"Fatal server error: {e}")
        raise
    finally:
        # Cleanup
        await cleanup_server()


def main():
    """
    Main entry point for the NDIS FastMCP server.
    This function is called when the server is run as a script or via the console script.
    """
    try:
        # Let FastMCP handle its own event loop
        app.run()
        
    except KeyboardInterrupt:
        logger.info("Server shutdown by user")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()