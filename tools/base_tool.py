#!/usr/bin/env python3
"""
Base Tool Interface for MCP Tools
================================

Defines the standard interface that all MCP tools must implement.
Each tool is a proper MCP client that communicates with specific MCP servers.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
import logging

logger = logging.getLogger(__name__)


class BaseMCPTool(ABC):
    """
    Abstract base class for all MCP tools.
    
    Each tool represents a client to a specific MCP server and provides
    a standardized interface for the orchestrator to use.
    """
    
    def __init__(self, server_url: str, server_name: str):
        """
        Initialize the MCP tool.
        
        Args:
            server_url: URL of the MCP server this tool connects to
            server_name: Human-readable name of the server
        """
        self.server_url = server_url
        self.server_name = server_name
        self.client = None
        self._capabilities = None
    
    async def __aenter__(self):
        """Async context manager entry."""
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.shutdown()
        
    @property
    @abstractmethod
    def tool_name(self) -> str:
        """Return the name of this tool."""
        pass
    
    @property
    @abstractmethod
    def tool_description(self) -> str:
        """Return description of what this tool does."""
        pass
    
    @property
    @abstractmethod
    def supported_operations(self) -> List[str]:
        """Return list of operations this tool supports."""
        pass
    
    @abstractmethod
    async def initialize(self) -> bool:
        """
        Initialize connection to the MCP server.
        
        Returns:
            True if initialization successful, False otherwise
        """
        pass
    
    @abstractmethod
    async def shutdown(self) -> None:
        """Clean shutdown of the MCP client connection."""
        pass
    
    @abstractmethod
    async def execute_operation(self, operation: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute a specific operation on this tool.
        
        Args:
            operation: Name of the operation to execute
            parameters: Parameters for the operation
            
        Returns:
            Result from the operation
        """
        pass
    
    @abstractmethod
    async def can_handle_query(self, query: str, context: Optional[Dict] = None) -> float:
        """
        Determine if this tool can handle the given query.
        
        Args:
            query: User query to analyze
            context: Optional context information
            
        Returns:
            Confidence score (0.0 - 1.0) indicating how well this tool can handle the query
        """
        pass
    
    async def get_server_capabilities(self) -> Dict[str, Any]:
        """Get capabilities from the MCP server."""
        if self._capabilities is None:
            self._capabilities = await self._fetch_capabilities()
        return self._capabilities
    
    @abstractmethod
    async def _fetch_capabilities(self) -> Dict[str, Any]:
        """Fetch capabilities from the server. Implemented by subclasses."""
        pass
    
    def __str__(self) -> str:
        return f"{self.tool_name} -> {self.server_name} ({self.server_url})"
