"""
Configuration management for NDIS MCP Server.
Handles environment variables and server settings.
"""

import os
from typing import Optional, Annotated
from pydantic import Field, ConfigDict
from pydantic_settings import BaseSettings, SettingsConfigDict


class MCPServerConfig(BaseSettings):
    """Configuration settings for the MCP server."""
    
    # Database configuration
    database_url: Annotated[str, Field(
        description="PostgreSQL database connection URL",
        alias="DATABASE_URL"
    )]
    
    # Server configuration
    server_name: Annotated[str, Field(
        default="ndis-mcp-server",
        description="Name of the MCP server",
        alias="MCP_SERVER_NAME"
    )]
    
    server_version: Annotated[str, Field(
        default="1.0.0",
        description="Version of the MCP server",
        alias="MCP_SERVER_VERSION"
    )]
    
    # Security configuration
    max_query_timeout: Annotated[int, Field(
        default=30,
        description="Maximum query execution timeout in seconds",
        alias="MAX_QUERY_TIMEOUT"
    )]
    
    max_connection_timeout: Annotated[int, Field(
        default=15,
        description="Maximum database connection timeout in seconds",
        alias="MAX_CONNECTION_TIMEOUT"
    )]
    
    # Logging configuration
    log_level: Annotated[str, Field(
        default="INFO",
        description="Logging level (DEBUG, INFO, WARNING, ERROR)",
        alias="LOG_LEVEL"
    )]
    
    enable_query_logging: Annotated[bool, Field(
        default=True,
        description="Enable detailed query execution logging",
        alias="ENABLE_QUERY_LOGGING"
    )]
    
    # Rate limiting
    max_queries_per_minute: Annotated[int, Field(
        default=60,
        description="Maximum queries allowed per minute per tenant",
        alias="MAX_QUERIES_PER_MINUTE"
    )]
    
    # Development settings
    debug_mode: Annotated[bool, Field(
        default=False,
        description="Enable debug mode",
        alias="DEBUG_MODE"
    )]
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )


def load_config() -> MCPServerConfig:
    """Load and validate configuration from environment."""
    return MCPServerConfig()


# Global configuration instance
settings = load_config()


def get_database_url() -> str:
    """Get the database URL, ensuring it's properly configured."""
    if not settings.database_url:
        raise ValueError(
            "DATABASE_URL environment variable is required. "
            "Please set it to your PostgreSQL connection string."
        )
    return settings.database_url


def get_server_info() -> dict:
    """Get server information for MCP initialization."""
    return {
        "name": settings.server_name,
        "version": settings.server_version,
        "protocol_version": "2024-11-05",  # MCP protocol version
        "capabilities": {
            "tools": {"listChanged": True},
            "resources": {"subscribe": False, "listChanged": False},
            "prompts": {"listChanged": False},
            "logging": {"enabled": settings.enable_query_logging}
        }
    }