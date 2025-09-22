"""
Basic server tests for NDIS FastMCP Server.
Simple tests to verify server loads and tools are available.
"""

import pytest
from ndis_mcp_server.server import app
from ndis_mcp_server.tools import get_tool_list, get_all_tools_info
from ndis_mcp_server.config import settings


class TestServerBasic:
    """Basic server functionality tests."""
    
    def test_fastmcp_server_loads_successfully(self):
        """Test that FastMCP server loads successfully."""
        assert app is not None
        assert app.name == "ndis-mcp-server"
        assert app.version == "1.0.0"
        print(f"FastMCP server loaded successfully: {app.name} v{app.version}")
    
    def test_available_tools(self):
        """Test that tools are available."""
        tools = get_tool_list()
        expected_tools = [
            'execute_read_only_sql_query',
            'get_database_schema_info', 
            'validate_sql_query'
        ]
        
        assert len(tools) == 3
        for tool in expected_tools:
            assert tool in tools
        
        print(f"Available tools: {tools}")
    
    def test_tool_metadata(self):
        """Test that tool metadata is properly configured."""
        all_tools = get_all_tools_info()
        
        assert len(all_tools) == 3
        
        # Check each tool has required metadata
        for tool_name, tool_info in all_tools.items():
            assert "name" in tool_info
            assert "description" in tool_info
            assert "parameters" in tool_info
            assert "required" in tool_info
            assert "category" in tool_info
            
        print("Tool metadata validation passed")
    
    def test_configuration_loaded(self):
        """Test that configuration is properly loaded."""
        assert settings.server_name == "ndis-mcp-server"
        assert settings.database_url is not None
        assert settings.log_level in ["DEBUG", "INFO", "WARNING", "ERROR"]
        assert settings.max_query_timeout > 0
        assert settings.max_queries_per_minute > 0
        
        print(f"Configuration loaded: {settings.server_name}")
        print(f"Database URL configured: {bool(settings.database_url)}")
        print(f"Log level: {settings.log_level}")
    
    def test_security_modules_import(self):
        """Test that security modules import successfully."""
        from ndis_mcp_server.security import SQLValidator, TenantValidator, QueryLimiter
        
        # Test basic functionality without database
        test_sql = "SELECT * FROM tenant_001.participants"
        
        # SQL validation should pass for valid SELECT
        result = SQLValidator.validate_read_only_query(test_sql)
        assert result is None  # None means validation passed
        
        # Tenant validation should pass for valid tenant ID
        tenant_result = TenantValidator.validate_tenant_id("tenant_001")
        assert tenant_result is None  # None means validation passed
        
        # Query complexity should return a number
        complexity = QueryLimiter.estimate_query_complexity(test_sql)
        assert isinstance(complexity, int)
        assert 1 <= complexity <= 10
        
        print("Security modules validated successfully")
    
    def test_database_manager_import(self):
        """Test that database manager imports without errors."""
        from ndis_mcp_server.database import db_manager
        
        assert db_manager is not None
        assert hasattr(db_manager, 'query_limiter')
        assert hasattr(db_manager, 'execute_read_only_query')
        
        print("Database manager imported successfully")
    
    def test_tool_functions_available(self):
        """Test that tool implementation functions are available."""
        from ndis_mcp_server.server import (
            _execute_read_only_sql_query_impl,
            _get_database_schema_info_impl,
            _validate_sql_query_impl
        )
        
        # Check that functions are callable
        assert callable(_execute_read_only_sql_query_impl)
        assert callable(_get_database_schema_info_impl) 
        assert callable(_validate_sql_query_impl)
        
        print("All tool implementation functions available")


if __name__ == "__main__":
    # Allow running this file directly for quick testing
    pytest.main([__file__, "-v", "-s"])