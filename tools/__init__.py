"""
MCP Tools Package
================

This package contains all MCP client tools for the DWH Assistant.

Each tool is a proper MCP client that communicates with specific MCP servers:
- QdrantMCPTool: Vector database operations (mcp-server-qdrant)
- MySQLMCPTool: SQL database operations (mcp-server-mysql) [TODO]
- HTTPMCPTool: HTTP requests and API calls (mcp-server-http) [TODO]
- FileMCPTool: File operations (mcp-server-filesystem) [TODO]

Architecture:
Orchestrator -> ToolManager -> MCPTool -> MCP Server (containerized)
"""

from .base_tool import BaseMCPTool
from .qdrant_mcp_tool import QdrantMCPTool
from .tool_manager import ToolManager

__all__ = [
    'BaseMCPTool',
    'QdrantMCPTool', 
    'ToolManager'
]
