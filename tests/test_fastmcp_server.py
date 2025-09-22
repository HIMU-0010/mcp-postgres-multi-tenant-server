"""
Test suite for NDIS FastMCP Server.
"""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from ndis_mcp_server.server import (
    app, 
    _execute_read_only_sql_query_impl,
    _get_database_schema_info_impl,
    _validate_sql_query_impl
)
from ndis_mcp_server.tools import get_tool_list, get_tool_info, TOOL_DEFINITIONS


class TestFastMCPServer:
    """Test cases for FastMCP server and tools."""
    
    def test_app_initialization(self):
        """Test that FastMCP app is properly initialized."""
        assert app.name == "ndis-mcp-server"
        assert app.version == "1.0.0"
        # FastMCP doesn't have a description attribute by default
    
    def test_tool_definitions(self):
        """Test that tool definitions are properly configured."""
        tools = get_tool_list()
        assert len(tools) == 3
        assert "execute_read_only_sql_query" in tools
        assert "get_database_schema_info" in tools
        assert "validate_sql_query" in tools
        
        # Test individual tool info
        sql_tool_info = get_tool_info("execute_read_only_sql_query")
        assert sql_tool_info["category"] == "database"
        assert "sql" in sql_tool_info["parameters"]
        assert "tenant_id" in sql_tool_info["required"]
    
    @pytest.mark.asyncio
    async def test_execute_read_only_sql_query_success(self):
        """Test successful SQL query execution with FastMCP."""
        with patch('ndis_mcp_server.server.db_manager') as mock_db:
            mock_db.execute_read_only_query = AsyncMock(return_value={
                "success": True,
                "data": [
                    {"id": 1, "name": "John Doe", "status": "active"},
                    {"id": 2, "name": "Jane Smith", "status": "active"}
                ],
                "metadata": {
                    "row_count": 2,
                    "execution_time_seconds": 0.045,
                    "tables_accessed": ["tenant_001.participants"],
                    "query_complexity": 2
                }
            })
            
            result = await _execute_read_only_sql_query_impl(
                sql="SELECT id, name, status FROM tenant_001.participants WHERE status = 'active'",
                tenant_id="tenant_001",
                user_id="test_user",
                description="Get active participants"
            )
            
            assert isinstance(result, str)
            assert "Query Results: 2 rows returned" in result
            assert "Execution Time: 0.045 seconds" in result
            assert "John Doe" in result
            assert "Jane Smith" in result
            assert "Query executed successfully" in result
    
    @pytest.mark.asyncio
    async def test_execute_read_only_sql_query_validation_error(self):
        """Test SQL query execution with validation errors."""
        with patch('ndis_mcp_server.server.db_manager') as mock_db:
            mock_db.execute_read_only_query = AsyncMock(
                side_effect=ValueError("Invalid SQL query: Forbidden SQL operation: DELETE")
            )
            
            result = await _execute_read_only_sql_query_impl(
                sql="DELETE FROM tenant_001.participants WHERE id = 1",
                tenant_id="tenant_001",
                user_id="test_user"
            )
            
            assert isinstance(result, str)
            assert "Validation Error:" in result
            assert "Forbidden SQL operation: DELETE" in result
    
    @pytest.mark.asyncio
    async def test_get_database_schema_info_tables(self):
        """Test getting database schema information for all tables."""
        with patch('ndis_mcp_server.server.db_manager') as mock_db:
            mock_db.execute_read_only_query = AsyncMock(return_value={
                "success": True,
                "data": [
                    {"table_name": "participants", "table_type": "BASE TABLE"},
                    {"table_name": "services", "table_type": "BASE TABLE"},
                    {"table_name": "providers", "table_type": "BASE TABLE"}
                ]
            })
            
            result = await _get_database_schema_info_impl(tenant_id="tenant_001")
            
            assert isinstance(result, str)
            assert "Database Schema Information for Tenant: tenant_001" in result
            assert "participants (BASE TABLE)" in result
            assert "services (BASE TABLE)" in result
            assert "providers (BASE TABLE)" in result
    
    @pytest.mark.asyncio
    async def test_get_database_schema_info_specific_table(self):
        """Test getting database schema information for a specific table."""
        with patch('ndis_mcp_server.server.db_manager') as mock_db:
            mock_db.execute_read_only_query = AsyncMock(return_value={
                "success": True,
                "data": [
                    {
                        "column_name": "id",
                        "data_type": "integer",
                        "is_nullable": "NO",
                        "column_default": "nextval('participants_id_seq'::regclass)",
                        "character_maximum_length": None
                    },
                    {
                        "column_name": "name",
                        "data_type": "character varying",
                        "is_nullable": "NO",
                        "column_default": None,
                        "character_maximum_length": 255
                    }
                ]
            })
            
            result = await _get_database_schema_info_impl(
                tenant_id="tenant_001",
                table_name="participants"
            )
            
            assert isinstance(result, str)
            assert "Table: tenant_001.participants" in result
            assert "id: integer NOT NULL" in result
            assert "name: character varying(255) NOT NULL" in result
    
    @pytest.mark.asyncio
    async def test_validate_sql_query_valid(self):
        """Test SQL query validation with valid query."""
        result = await _validate_sql_query_impl(
            sql="SELECT id, name FROM tenant_001.participants WHERE status = 'active'",
            tenant_id="tenant_001"
        )
        
        assert isinstance(result, str)
        assert "PASSED: Tenant ID Validation" in result
        assert "PASSED: SQL Safety Validation" in result
        assert "PASSED: Tenant Context Validation" in result
        assert "SUCCESS: Overall Validation PASSED" in result
    
    @pytest.mark.asyncio
    async def test_validate_sql_query_invalid(self):
        """Test SQL query validation with invalid query."""
        result = await _validate_sql_query_impl(
            sql="DELETE FROM participants WHERE id = 1",
            tenant_id="tenant_001"
        )
        
        assert isinstance(result, str)
        assert "FAILED: SQL Safety Validation" in result
        assert "FAILED: Tenant Context Validation" in result
        assert "WARNING: Overall Validation FAILED" in result
        assert "Forbidden SQL operation" in result
    
    @pytest.mark.asyncio
    async def test_server_setup_and_cleanup(self):
        """Test server setup and cleanup functions."""
        from ndis_mcp_server.server import setup_server, cleanup_server
        
        with patch('ndis_mcp_server.server.db_manager') as mock_db:
            # Mock successful health check
            mock_db.initialize_pool = AsyncMock()
            mock_db.health_check = AsyncMock(return_value={
                "healthy": True,
                "response_time_seconds": 0.001
            })
            mock_db.close_pool = AsyncMock()
            
            # Test setup
            await setup_server()
            mock_db.initialize_pool.assert_called_once()
            mock_db.health_check.assert_called_once()
            
            # Test cleanup
            await cleanup_server()
            mock_db.close_pool.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_server_setup_health_check_failure(self):
        """Test server setup with health check failure."""
        from ndis_mcp_server.server import setup_server
        
        with patch('ndis_mcp_server.server.db_manager') as mock_db:
            # Mock failed health check
            mock_db.initialize_pool = AsyncMock()
            mock_db.health_check = AsyncMock(return_value={
                "healthy": False,
                "error": "Connection failed"
            })
            
            # Test that setup raises an error
            with pytest.raises(RuntimeError, match="Database health check failed"):
                await setup_server()
    
    def test_tool_metadata_consistency(self):
        """Test that tool metadata is consistent."""
        for tool_name, tool_info in TOOL_DEFINITIONS.items():
            assert "name" in tool_info
            assert "description" in tool_info
            assert "parameters" in tool_info
            assert "required" in tool_info
            assert "category" in tool_info
            
            # Check that required parameters are subset of all parameters
            required = set(tool_info["required"])
            all_params = set(tool_info["parameters"])
            assert required.issubset(all_params), f"Required params not in all params for {tool_name}"


class TestFastMCPUtilities:
    """Test utility functions for FastMCP tools."""
    
    def test_get_tool_list(self):
        """Test getting list of available tools."""
        tools = get_tool_list()
        assert isinstance(tools, list)
        assert len(tools) == 3
        assert all(isinstance(tool, str) for tool in tools)
    
    def test_get_tool_info(self):
        """Test getting information about specific tools."""
        info = get_tool_info("execute_read_only_sql_query")
        assert info["name"] == "execute_read_only_sql_query"
        assert info["category"] == "database"
        
        # Test non-existent tool
        empty_info = get_tool_info("non_existent_tool")
        assert empty_info == {}
    
    def test_validate_required_params(self):
        """Test parameter validation utility."""
        from ndis_mcp_server.tools import validate_required_params
        
        # Test with all required params present
        params = {"sql": "SELECT * FROM table", "tenant_id": "tenant_001", "user_id": "user123"}
        required = ["sql", "tenant_id", "user_id"]
        missing = validate_required_params(params, required)
        assert missing == []
        
        # Test with missing params
        params = {"sql": "SELECT * FROM table"}
        missing = validate_required_params(params, required)
        assert "tenant_id" in missing
        assert "user_id" in missing
        assert len(missing) == 2
    
    def test_sanitize_response_text(self):
        """Test response text sanitization."""
        from ndis_mcp_server.tools import sanitize_response_text
        
        # Test normal text
        text = "This is normal text"
        result = sanitize_response_text(text)
        assert result == text
        
        # Test long text truncation
        long_text = "x" * 20000
        result = sanitize_response_text(long_text, max_length=100)
        assert len(result) <= 120  # 100 + "... (truncated)"
        assert result.endswith("... (truncated)")
        
        # Test empty text
        result = sanitize_response_text("")
        assert result == ""
        
        # Test None text
        result = sanitize_response_text(None)
        assert result == ""