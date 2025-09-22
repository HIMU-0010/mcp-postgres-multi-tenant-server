"""
Security and validation utilities for NDIS MCP Server.
Provides SQL validation, injection prevention, and tenant isolation.
"""

import re
from typing import Optional, Set, List
from enum import Enum


class SecurityLevel(Enum):
    """Security levels for different operations."""
    READ_ONLY = "read_only"
    LIMITED_WRITE = "limited_write"
    ADMIN = "admin"


class SQLValidator:
    """Validates SQL queries for security and compliance."""
    
    # Forbidden SQL operations for read-only mode
    FORBIDDEN_OPERATIONS = {
        "DELETE", "DROP", "UPDATE", "INSERT", "ALTER", "TRUNCATE",
        "CREATE", "GRANT", "REVOKE", "EXEC", "EXECUTE", "CALL",
        "MERGE", "UPSERT", "REPLACE", "LOAD", "COPY", "BULK",
        "BACKUP", "RESTORE", "REINDEX", "VACUUM", "ANALYZE"
    }
    
    # Dangerous SQL patterns
    DANGEROUS_PATTERNS = [
        r";\s*--",  # Comment injection
        r";\s*/\*",  # Block comment injection
        r"\bUNION\s+ALL\s+SELECT\b",  # Union injection (basic)
        r"\bINTO\s+OUTFILE\b",  # File operations
        r"\bINTO\s+DUMPFILE\b",  # File operations
        r"\bLOAD_FILE\b",  # File operations
        r"\bxp_cmdshell\b",  # SQL Server command execution
        r"\bsp_executesql\b",  # SQL Server dynamic execution
    ]
    
    # Required tenant context patterns
    TENANT_PATTERNS = [
        r"\btenant_\w+\.",  # Schema-based tenancy
        r"tenant_id\s*=\s*['\"]",  # WHERE clause tenancy
        r"@tenant_id",  # Parameter-based tenancy
    ]
    
    @classmethod
    def validate_read_only_query(cls, sql: str) -> Optional[str]:
        """
        Validate that SQL query is safe for read-only execution.
        
        Args:
            sql: SQL query to validate
            
        Returns:
            Error message if validation fails, None if valid
        """
        if not sql or not sql.strip():
            return "Empty SQL query"
        
        sql_upper = sql.upper().strip()
        
        # Check for forbidden operations using word boundaries
        for operation in cls.FORBIDDEN_OPERATIONS:
            pattern = r'\b' + re.escape(operation) + r'\b'
            if re.search(pattern, sql_upper):
                return f"Forbidden SQL operation: {operation}. Only SELECT queries allowed."
        
        # Check for dangerous patterns
        for pattern in cls.DANGEROUS_PATTERNS:
            if re.search(pattern, sql_upper, re.IGNORECASE):
                return f"Potentially dangerous SQL pattern detected"
        
        # Ensure query starts with SELECT (after whitespace/comments)
        cleaned_sql = re.sub(r'^\s*(--.*?\n|/\*.*?\*/)*\s*', '', sql, flags=re.DOTALL)
        if not cleaned_sql.upper().startswith('SELECT'):
            return "Only SELECT queries are allowed"
        
        return None
    
    @classmethod
    def validate_tenant_context(cls, sql: str, tenant_id: str) -> Optional[str]:
        """
        Validate that SQL query includes proper tenant context.
        
        Args:
            sql: SQL query to validate
            tenant_id: Required tenant identifier
            
        Returns:
            Error message if validation fails, None if valid
        """
        if not tenant_id:
            return "Tenant ID is required"
        
        # Check if tenant_id appears in the query
        if tenant_id not in sql:
            return f"Query must include tenant context: {tenant_id}"
        
        # Check for proper tenant pattern usage
        has_tenant_pattern = any(
            re.search(pattern, sql, re.IGNORECASE) 
            for pattern in cls.TENANT_PATTERNS
        )
        
        if not has_tenant_pattern:
            return "Query must use proper tenant isolation pattern"
        
        return None
    
    @classmethod
    def sanitize_query_for_logging(cls, sql: str) -> str:
        """
        Sanitize SQL query for safe logging (remove potential sensitive data).
        
        Args:
            sql: SQL query to sanitize
            
        Returns:
            Sanitized query string
        """
        # Replace potential sensitive values with placeholders
        sanitized = re.sub(
            r"(['\"])([^'\"]*?)(\1)",  # String literals
            r"\1***\3",
            sql
        )
        
        # Replace numbers that might be sensitive IDs
        sanitized = re.sub(
            r"\b\d{6,}\b",  # Numbers with 6+ digits
            "***",
            sanitized
        )
        
        return sanitized
    
    @classmethod
    def extract_table_references(cls, sql: str) -> Set[str]:
        """
        Extract table references from SQL query for auditing.
        
        Args:
            sql: SQL query to analyze
            
        Returns:
            Set of table names referenced in the query
        """
        tables = set()
        
        # Basic table extraction patterns
        patterns = [
            r'\bFROM\s+([a-zA-Z_][a-zA-Z0-9_]*(?:\.[a-zA-Z_][a-zA-Z0-9_]*)*)',
            r'\bJOIN\s+([a-zA-Z_][a-zA-Z0-9_]*(?:\.[a-zA-Z_][a-zA-Z0-9_]*)*)',
            r'\bINTO\s+([a-zA-Z_][a-zA-Z0-9_]*(?:\.[a-zA-Z_][a-zA-Z0-9_]*)*)',
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, sql, re.IGNORECASE)
            tables.update(matches)
        
        return tables


class TenantValidator:
    """Validates tenant access and permissions."""
    
    @staticmethod
    def validate_tenant_id(tenant_id: str) -> Optional[str]:
        """
        Validate tenant ID format and safety.
        
        Args:
            tenant_id: Tenant identifier to validate
            
        Returns:
            Error message if validation fails, None if valid
        """
        if not tenant_id:
            return "Tenant ID is required"
        
        # Check format (alphanumeric + underscore, starting with letter)
        if not re.match(r'^[a-zA-Z][a-zA-Z0-9_]*$', tenant_id):
            return "Invalid tenant ID format"
        
        # Check length
        if len(tenant_id) < 3 or len(tenant_id) > 50:
            return "Tenant ID must be between 3 and 50 characters"
        
        # Check for SQL injection attempts
        dangerous_chars = ["'", '"', ";", "--", "/*", "*/", "\\"]
        if any(char in tenant_id for char in dangerous_chars):
            return "Tenant ID contains forbidden characters"
        
        return None
    
    @staticmethod
    def create_tenant_context_sql(tenant_id: str) -> str:
        """
        Create SQL command to set tenant context for RLS.
        
        Args:
            tenant_id: Tenant identifier
            
        Returns:
            SQL command to set tenant context
        """
        # Validate tenant ID first
        error = TenantValidator.validate_tenant_id(tenant_id)
        if error:
            raise ValueError(f"Invalid tenant ID: {error}")
        
        return f"SELECT set_tenant_context('{tenant_id}')"


class QueryLimiter:
    """Manages query rate limiting and resource constraints."""
    
    def __init__(self, max_queries_per_minute: int = 60):
        self.max_queries_per_minute = max_queries_per_minute
        self.query_history: dict = {}  # tenant_id -> list of timestamps
    
    def check_rate_limit(self, tenant_id: str) -> Optional[str]:
        """
        Check if tenant has exceeded rate limit.
        
        Args:
            tenant_id: Tenant identifier
            
        Returns:
            Error message if rate limit exceeded, None if allowed
        """
        import time
        
        current_time = time.time()
        minute_ago = current_time - 60
        
        # Initialize or clean history for tenant
        if tenant_id not in self.query_history:
            self.query_history[tenant_id] = []
        
        # Remove old entries
        self.query_history[tenant_id] = [
            timestamp for timestamp in self.query_history[tenant_id]
            if timestamp > minute_ago
        ]
        
        # Check current count
        current_count = len(self.query_history[tenant_id])
        if current_count >= self.max_queries_per_minute:
            return f"Rate limit exceeded: {current_count} queries in last minute"
        
        # Record current query
        self.query_history[tenant_id].append(current_time)
        
        return None
    
    @staticmethod
    def estimate_query_complexity(sql: str) -> int:
        """
        Estimate query complexity for resource management.
        
        Args:
            sql: SQL query to analyze
            
        Returns:
            Complexity score (1-10)
        """
        complexity = 1
        sql_upper = sql.upper()
        
        # Check for complex operations
        if 'JOIN' in sql_upper:
            complexity += sql_upper.count('JOIN')
        if 'SUBQUERY' in sql_upper or '(' in sql:
            complexity += 2
        if 'GROUP BY' in sql_upper:
            complexity += 1
        if 'ORDER BY' in sql_upper:
            complexity += 1
        if 'HAVING' in sql_upper:
            complexity += 1
        if 'WINDOW' in sql_upper or 'OVER' in sql_upper:
            complexity += 2
        
        return min(complexity, 10)  # Cap at 10