"""
Utility functions for FastMCP tools.
All tools are now defined directly in server.py using FastMCP decorators.
This module provides helper functions and constants.
"""

import logging
from typing import List, Dict, Any

logger = logging.getLogger(__name__)

# Tool metadata for documentation and testing
TOOL_DEFINITIONS = {
    "execute_read_only_sql_query": {
        "name": "execute_read_only_sql_query",
        "description": "Execute safe, read-only SQL queries against the NDIS database",
        "parameters": ["sql", "tenant_id", "user_id", "description"],
        "required": ["sql", "tenant_id", "user_id"],
        "category": "database"
    },
    "get_database_schema_info": {
        "name": "get_database_schema_info", 
        "description": "Get comprehensive NDIS database schema with table relationships, common query patterns, and business context. This tool provides detailed information about table structures, foreign keys, and example queries to help generate accurate SQL.",
        "parameters": ["tenant_id", "table_name", "schema_type"],
        "required": ["tenant_id"],
        "category": "schema"
    },
    "validate_sql_query": {
        "name": "validate_sql_query",
        "description": "Validate SQL query for safety and compliance",
        "parameters": ["sql", "tenant_id"],
        "required": ["sql", "tenant_id"],
        "category": "validation"
    }
}


def get_tool_list() -> List[str]:
    """Get list of available tool names."""
    return list(TOOL_DEFINITIONS.keys())


def get_tool_info(tool_name: str) -> Dict[str, Any]:
    """Get information about a specific tool."""
    return TOOL_DEFINITIONS.get(tool_name, {})


def get_all_tools_info() -> Dict[str, Dict[str, Any]]:
    """Get information about all available tools."""
    return TOOL_DEFINITIONS.copy()


def format_tool_response(success: bool, data: Any = None, error: str = None) -> Dict[str, Any]:
    """
    Format a standardized tool response.
    
    Args:
        success: Whether the operation was successful
        data: Response data (if successful)
        error: Error message (if failed)
    
    Returns:
        Formatted response dictionary
    """
    response = {"success": success}
    
    if success and data is not None:
        response["data"] = data
    elif not success and error:
        response["error"] = error
    
    return response


def log_tool_execution(tool_name: str, user_id: str, tenant_id: str = None, success: bool = True):
    """
    Log tool execution for audit purposes.
    
    Args:
        tool_name: Name of the executed tool
        user_id: User who executed the tool
        tenant_id: Tenant context (if applicable)
        success: Whether execution was successful
    """
    context = f"user={user_id}"
    if tenant_id:
        context += f", tenant={tenant_id}"
    
    status = "SUCCESS" if success else "FAILED"
    logger.info(f"Tool execution: {tool_name} [{context}] - {status}")


# Helper functions for common operations
def validate_required_params(params: Dict[str, Any], required: List[str]) -> List[str]:
    """
    Validate that all required parameters are present.
    
    Args:
        params: Parameter dictionary
        required: List of required parameter names
    
    Returns:
        List of missing parameter names
    """
    missing = []
    for param in required:
        if param not in params or params[param] is None:
            missing.append(param)
    return missing


def sanitize_response_text(text: str, max_length: int = 10000) -> str:
    """
    Sanitize response text for safe display.
    
    Args:
        text: Text to sanitize
        max_length: Maximum allowed length
    
    Returns:
        Sanitized text
    """
    if not text:
        return ""
    
    # Limit length
    if len(text) > max_length:
        text = text[:max_length] + "... (truncated)"
    
    # Remove any potentially problematic characters
    # (Additional sanitization can be added here as needed)
    
    return text