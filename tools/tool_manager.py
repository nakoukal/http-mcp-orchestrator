#!/usr/bin/env python3
"""
Tool Manager for MCP Tools
==========================

Manages all MCP tools and provides unified interface for the orchestrator.
Handles tool initialization, selection, and execution.
"""

import asyncio
import logging
from typing import Dict, List, Optional, Any, Tuple
from contextlib import AsyncExitStack
import os

from .base_tool import BaseMCPTool
from .qdrant_mcp_tool import QdrantMCPTool

logger = logging.getLogger(__name__)


class ToolManager:
    """
    Manages all available MCP tools and provides unified interface.
    """
    
    def __init__(self, embedding_client=None):
        """
        Initialize tool manager.
        
        Args:
            embedding_client: OpenAI-compatible client for embeddings
        """
        self.embedding_client = embedding_client
        self.tools: Dict[str, BaseMCPTool] = {}
        self.exit_stack = AsyncExitStack()
        self._initialized = False
    
    async def __aenter__(self):
        """Async context manager entry."""
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.shutdown()
    
    async def initialize(self) -> bool:
        """Initialize all available tools."""
        try:
            logger.info("🔧 Initializing MCP tools...")
            
            # Initialize Qdrant tool
            qdrant_tool = QdrantMCPTool(
                server_url=os.getenv('QDRANT_MCP_URL', 'http://localhost:8000/mcp/'),
                embedding_client=self.embedding_client
            )
            
            if await qdrant_tool.initialize():
                self.tools["qdrant"] = qdrant_tool
                logger.info(f"✅ {qdrant_tool.tool_name} initialized")
            else:
                logger.error(f"❌ Failed to initialize {qdrant_tool.tool_name}")
                await qdrant_tool.shutdown()  # Cleanup on failure
            
            # TODO: Initialize other tools (MySQL, HTTP, File, etc.)
            # mysql_tool = MySQLMCPTool(...)
            # http_tool = HTTPMCPTool(...)
            # file_tool = FileMCPTool(...)
            
            self._initialized = True
            logger.info(f"✅ Tool manager initialized with {len(self.tools)} tools")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error initializing tool manager: {e}")
            return False
    
    async def shutdown(self) -> None:
        """Shutdown all tools."""
        try:
            # Shutdown all tools individually
            for tool_name, tool in self.tools.items():
                try:
                    await tool.shutdown()
                    logger.debug(f"✅ {tool_name} shutdown complete")
                except Exception as e:
                    logger.error(f"❌ Error shutting down {tool_name}: {e}")
            
            # Clear tools dict
            self.tools.clear()
            
            # Shutdown exit stack
            await self.exit_stack.aclose()
            logger.info("✅ All tools shutdown complete")
        except Exception as e:
            logger.error(f"❌ Error during tool shutdown: {e}")
    
    def get_available_tools(self) -> List[str]:
        """Get list of available tool names."""
        return list(self.tools.keys())
    
    def get_tool_info(self, tool_name: str) -> Optional[Dict[str, Any]]:
        """Get information about a specific tool."""
        if tool_name not in self.tools:
            return None
        
        tool = self.tools[tool_name]
        return {
            "name": tool.tool_name,
            "description": tool.tool_description,
            "operations": tool.supported_operations,
            "server": tool.server_name,
            "server_url": tool.server_url
        }
    
    def get_all_tools_info(self) -> Dict[str, Dict[str, Any]]:
        """Get information about all available tools."""
        return {
            tool_name: self.get_tool_info(tool_name)
            for tool_name in self.tools.keys()
        }
    
    async def analyze_query_and_select_tools(self, query: str, context: Optional[Dict] = None) -> List[Tuple[str, float]]:
        """
        Analyze query and return ranked list of tools that can handle it.
        
        Args:
            query: User query to analyze
            context: Optional context information
            
        Returns:
            List of (tool_name, confidence_score) tuples, sorted by confidence desc
        """
        if not self._initialized:
            logger.warning("⚠️ Tool manager not initialized")
            return []
        
        tool_scores = []
        
        for tool_name, tool in self.tools.items():
            try:
                confidence = await tool.can_handle_query(query, context)
                if confidence > 0:
                    tool_scores.append((tool_name, confidence))
                    logger.debug(f"🎯 {tool_name}: confidence = {confidence:.2f}")
            except Exception as e:
                logger.error(f"❌ Error getting confidence from {tool_name}: {e}")
        
        # Sort by confidence descending
        tool_scores.sort(key=lambda x: x[1], reverse=True)
        
        return tool_scores
    
    async def execute_with_tool(self, tool_name: str, operation: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute operation with specific tool.
        
        Args:
            tool_name: Name of the tool to use
            operation: Operation to execute
            parameters: Parameters for the operation
            
        Returns:
            Result from the tool
        """
        if tool_name not in self.tools:
            return {
                "success": False,
                "error": f"Tool '{tool_name}' not available",
                "available_tools": self.get_available_tools()
            }
        
        tool = self.tools[tool_name]
        
        try:
            logger.info(f"🔧 Executing {operation} with {tool_name}")
            result = await tool.execute_operation(operation, parameters)
            
            # Add metadata to result
            if isinstance(result, dict):
                result["tool_used"] = tool_name
                result["operation"] = operation
            
            return result
            
        except Exception as e:
            logger.error(f"❌ Error executing {operation} with {tool_name}: {e}")
            return {
                "success": False,
                "error": str(e),
                "tool_used": tool_name,
                "operation": operation
            }
    
    async def execute_with_best_tool(self, query: str, operation: str = None, parameters: Dict[str, Any] = None, context: Optional[Dict] = None) -> Dict[str, Any]:
        """
        Automatically select and execute with the best tool for the query.
        
        Args:
            query: User query
            operation: Specific operation (if None, will use default for tool)
            parameters: Parameters for operation
            context: Optional context
            
        Returns:
            Result from the best tool
        """
        if parameters is None:
            parameters = {}
        
        # Get ranked tools
        tool_scores = await self.analyze_query_and_select_tools(query, context)
        
        if not tool_scores:
            return {
                "success": False,
                "error": "No tools available to handle this query",
                "query": query
            }
        
        # Try tools in order of confidence
        for tool_name, confidence in tool_scores:
            logger.info(f"🎯 Trying {tool_name} (confidence: {confidence:.2f})")
            
            # Determine operation if not specified
            if operation is None:
                if tool_name == "qdrant":
                    operation = "search_semantic"
                else:
                    # Use first supported operation as default
                    tool = self.tools[tool_name]
                    operation = tool.supported_operations[0] if tool.supported_operations else "default"
            
            # Add query to parameters if not present
            if "query" not in parameters:
                parameters["query"] = query
            
            # Add collection_name from context if provided and tool supports it
            if context and "collection_name" in context and tool_name in ["qdrant_tool", "qdrant"]:
                parameters["collection"] = context["collection_name"]
                logger.debug(f"📁 Setting collection parameter: {context['collection_name']}")
            
            result = await self.execute_with_tool(tool_name, operation, parameters)
            
            # If successful, return result
            if result.get("success", False):
                result["confidence"] = confidence
                result["tool_selection"] = "automatic"
                return result
            else:
                logger.warning(f"❌ {tool_name} failed: {result.get('error', 'Unknown error')}")
        
        # If all tools failed
        return {
            "success": False,
            "error": "All tools failed to handle the query",
            "query": query,
            "attempted_tools": [tool_name for tool_name, _ in tool_scores]
        }
    
    async def get_server_capabilities(self, tool_name: str) -> Dict[str, Any]:
        """Get capabilities from specific tool's server."""
        if tool_name not in self.tools:
            return {"error": f"Tool '{tool_name}' not available"}
        
        try:
            return await self.tools[tool_name].get_server_capabilities()
        except Exception as e:
            return {"error": str(e)}
    
    def __str__(self) -> str:
        tool_list = "\n".join([f"  - {name}: {tool}" for name, tool in self.tools.items()])
        return f"ToolManager with {len(self.tools)} tools:\n{tool_list}"
