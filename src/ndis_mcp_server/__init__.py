"""
NDIS MCP Server - Model Context Protocol server for NDIS database operations.

This package provides a secure, MCP-compliant server for accessing NDIS
participant and service data through Claude Desktop and other MCP clients.
"""

__version__ = "1.0.0"
__author__ = "NDIS Team"
__description__ = "NDIS Database MCP Server"

from .server import create_server, main

__all__ = ["create_server", "main"]