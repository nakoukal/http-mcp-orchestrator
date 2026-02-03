#!/usr/bin/env python3
"""
Qdrant MCP Tool
==============

MCP client tool for Qdrant vector database operations.
Uses official MCP Client SDK for proper protocol compliance.
"""

import asyncio
import logging
import os
from typing import Dict, Any, List, Optional
import json
from dotenv import load_dotenv

try:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    MCP_AVAILABLE = True
except ImportError:
    MCP_AVAILABLE = False
    logging.warning("MCP SDK not available, falling back to HTTP implementation")

from .base_tool import BaseMCPTool

# Load environment variables
load_dotenv()

logger = logging.getLogger(__name__)


class QdrantMCPTool(BaseMCPTool):
    """
    Qdrant vector database tool using official MCP Client SDK.
    
    Communicates with mcp-server-qdrant for vector operations.
    """
    
    def __init__(self, server_url: str = None, embedding_client=None):
        """
        Initialize Qdrant MCP tool.
        
        Args:
            server_url: URL of the Qdrant MCP server (for HTTP fallback)
            embedding_client: OpenAI-compatible client for embeddings
        """
        # Default URL - use localhost when running outside Docker
        if server_url is None:
            server_url = os.getenv('QDRANT_MCP_URL', 'http://localhost:8000/mcp/')
        
        # Auto-convert Docker hostname to localhost for local development
        # Can be disabled by setting DISABLE_HOSTNAME_CONVERSION=true
        if ('qdrant-mcp-server' in server_url and 
            os.getenv('DISABLE_HOSTNAME_CONVERSION', 'false').lower() != 'true'):
            # Check if we can reach the Docker hostname first
            import socket
            import urllib.parse
            try:
                # Extract port from server_url instead of hardcoding
                parsed_url = urllib.parse.urlparse(server_url)
                port = parsed_url.port or (8000 if 'qdrant-mcp-server' in server_url else 8083)
                
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(1)
                result = sock.connect_ex(('qdrant-mcp-server', port))
                sock.close()
                if result != 0:
                    # Cannot reach Docker hostname, convert to localhost
                    server_url = server_url.replace('qdrant-mcp-server', 'localhost')
                    logger.info(f"🔄 Converted Docker hostname to localhost: {server_url}")
            except:
                # Error checking, default to localhost conversion
                server_url = server_url.replace('qdrant-mcp-server', 'localhost')
                logger.info(f"🔄 Converted Docker hostname to localhost: {server_url}")
        
        super().__init__(server_url, "Qdrant Vector Database")
        
        self.embedding_client = embedding_client
        self.embedding_model = os.getenv('EMBEDDING_MODEL', 'cohere.embed-multilingual-v3')
        self.default_collection = os.getenv('QDRANT_COLLECTION_NAME', 'dwh')
        
        # MCP Client session
        self.session: Optional[ClientSession] = None
        
        logger.info(f"🔧 Qdrant tool initialized with URL: {self.server_url}")
        
    @property
    def tool_name(self) -> str:
        return "qdrant_tool"
    
    @property
    def tool_description(self) -> str:
        return "Vector database search, embeddings, semantic search, document retrieval"
    
    @property
    def supported_operations(self) -> List[str]:
        return [
            "search_vectors",
            "search_text", 
            "search_semantic",
            "list_collections",
            "get_collection_info",
            "generate_embedding"
        ]
    
    async def initialize(self) -> bool:
        """Initialize MCP client connection."""
        try:
            # For now, use HTTP communication since the containerized MCP server 
            # provides HTTP interface on port 8083
            # Note: MCP servers typically don't respond to GET on root URL,
            # so we just verify the URL format and assume connectivity
            
            # Basic URL validation
            if not self.server_url or not self.server_url.startswith('http'):
                logger.error(f"❌ Invalid MCP server URL: {self.server_url}")
                return False
            
            # Test HTTP connection to MCP server (optional check)
            import aiohttp
            import ssl
            test_url = self.server_url.rstrip('/') + '/'
            
            # Configure SSL context for HTTP connections
            ssl_context = False if test_url.startswith('http://') else ssl.create_default_context()
            connector = aiohttp.TCPConnector(ssl=ssl_context)
            
            async with aiohttp.ClientSession(connector=connector) as session:
                try:
                    async with session.get(test_url, timeout=aiohttp.ClientTimeout(total=2)) as response:
                        if response.status == 200:
                            logger.debug(f"✅ HTTP connection to MCP server successful: {test_url}")
                        elif response.status == 406:
                            # 406 Not Acceptable is expected for MCP servers on GET /
                            # This just means the server is running but doesn't accept GET on root
                            logger.debug(f"✅ MCP server is running (status 406 expected): {test_url}")
                        else:
                            logger.debug(f"ℹ️ MCP server responded with status {response.status}")
                        return True  # Any response indicates server is reachable
                except Exception as e:
                    logger.error(f"❌ Cannot connect to MCP server at {test_url}: {e}")
                    return False
                
        except Exception as e:
            logger.error(f"❌ Failed to initialize Qdrant MCP tool: {e}")
            return False
    
    async def shutdown(self) -> None:
        """Clean shutdown of MCP client."""
        if self.session:
            try:
                await self.session.__aexit__(None, None, None)
                logger.info("✅ MCP client shutdown complete")
            except Exception as e:
                logger.error(f"❌ Error during MCP client shutdown: {e}")
    
    async def execute_operation(self, operation: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Execute operation using MCP protocol."""
        try:
            if operation == "search_semantic":
                # High-level semantic search operation
                return await self._semantic_search(
                    query=parameters.get("query", ""),
                    collection=parameters.get("collection", self.default_collection),
                    limit=parameters.get("limit", 5),
                    score_threshold=parameters.get("score_threshold", 0.3),
                    filters=parameters.get("filters", None)
                )
            elif operation == "generate_embedding":
                # Generate embedding for query
                return await self._generate_embedding(parameters.get("text", ""))
            else:
                # Direct MCP tool call
                # Pro operace, které potřebují collection_name, použij defaultní pokud není zadána
                if operation in ["get_collection_info", "search_text"] and "collection_name" not in parameters:
                    parameters = dict(parameters)  # Create copy to avoid modifying original
                    parameters["collection_name"] = self.default_collection
                    
                return await self._call_mcp_tool(operation, parameters)
                
        except Exception as e:
            logger.error(f"❌ Error executing operation '{operation}': {e}")
            return {
                "success": False,
                "error": str(e),
                "operation": operation,
                "parameters": parameters
            }
    
    async def can_handle_query(self, query: str, context: Optional[Dict] = None) -> float:
        """Determine confidence for handling this query."""
        query_lower = query.lower()
        
        # High confidence keywords
        high_confidence_keywords = [
            "search", "find", "hledej", "najdi", "vyhledej", "podobn", "sémantick",
            "vector", "embedding", "kolekc", "collection", "qdrant", "dokumentace",
            "dwh", "serial", "dodací", "výrobky", "produkty"
        ]
        
        # Medium confidence keywords  
        medium_confidence_keywords = [
            "jak", "co", "jaké", "kde", "proč", "způsob", "postup",
            "informace", "data", "report", "analýza", "porovnání"
        ]
        
        # Calculate confidence
        high_matches = sum(1 for keyword in high_confidence_keywords if keyword in query_lower)
        medium_matches = sum(1 for keyword in medium_confidence_keywords if keyword in query_lower)
        
        if high_matches > 0:
            return min(0.9, 0.6 + (high_matches * 0.1))
        elif medium_matches > 0:
            return min(0.6, 0.3 + (medium_matches * 0.1))
        else:
            return 0.2  # Default low confidence for any query
    
    async def _fetch_capabilities(self) -> Dict[str, Any]:
        """Fetch server capabilities."""
        try:
            if self.session:
                # Use MCP SDK to get server capabilities
                capabilities = await self.session.list_tools()
                return {
                    "tools": [tool.name for tool in capabilities.tools],
                    "protocol": "MCP",
                    "transport": "stdio"
                }
            else:
                # HTTP fallback
                return {
                    "tools": self.supported_operations,
                    "protocol": "HTTP",
                    "transport": "http"
                }
        except Exception as e:
            logger.error(f"❌ Error fetching capabilities: {e}")
            return {"error": str(e)}
    
    async def _call_mcp_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Call MCP tool using HTTP communication."""
        # For now, always use HTTP since our MCP server runs as HTTP service
        return await self._http_fallback_call(tool_name, arguments)
    
    async def _http_fallback_call(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """
        HTTP communication with MCP server using full MCP protocol.
        Implements proper MCP workflow: initialize → initialized → tools/call
        """
        import aiohttp
        import ssl
        
        logger.debug(f"📤 Calling MCP tool '{tool_name}' on {self.server_url}")
        logger.debug(f"📋 Arguments: {json.dumps(arguments, indent=2)}")
        
        # Configure SSL context for HTTP connections
        ssl_context = False if self.server_url.startswith('http://') else ssl.create_default_context()
        connector = aiohttp.TCPConnector(ssl=ssl_context)
        
        async with aiohttp.ClientSession(connector=connector) as session:
            try:
                # STEP 1: Initialize MCP session
                init_request = {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {"tools": {}},
                        "clientInfo": {"name": "dwh-assistant-qdrant-tool", "version": "2.0.0"}
                    }
                }
                
                headers = {
                    "Content-Type": "application/json",
                    "Accept": "application/json, text/event-stream"
                }
                
                # Initialize request
                async with session.post(
                    self.server_url,
                    json=init_request,
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=30)
                ) as response:
                    
                    if response.status != 200:
                        error_text = await response.text()
                        logger.error(f"❌ Initialize failed {response.status}: {error_text}")
                        return {"success": False, "error": f"MCP initialize failed: {response.status}"}
                    
                    # Get session ID from headers
                    session_id = response.headers.get('Mcp-Session-Id')
                    if not session_id:
                        logger.warning("⚠️ No session ID in response")
                    else:
                        logger.debug(f"✅ Session ID: {session_id}")
                        headers["Mcp-Session-Id"] = session_id
                    
                    # Parse SSE response for initialize result
                    async for line in response.content:
                        line_str = line.decode('utf-8').strip()
                        if line_str.startswith('data: '):
                            try:
                                init_result = json.loads(line_str[6:])
                                logger.debug(f"✅ Initialize result: {init_result}")
                                break
                            except json.JSONDecodeError:
                                continue
                
                # STEP 2: Send initialized notification
                notif_request = {"jsonrpc": "2.0", "method": "notifications/initialized"}
                async with session.post(
                    self.server_url,
                    json=notif_request,
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=30)
                ) as response:
                    if response.status not in [200, 202]:
                        logger.warning(f"⚠️ Initialized notification failed: {response.status}")
                    else:
                        logger.debug(f"✅ Initialized notification sent: {response.status}")
                
                # STEP 3: Call actual tool
                tool_request = {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/call",
                    "params": {
                        "name": tool_name,
                        "arguments": arguments
                    }
                }
                
                async with session.post(
                    self.server_url,
                    json=tool_request,
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=30)
                ) as response:
                    
                    if response.status == 200:
                        # Parse SSE response line by line
                        result_found = False
                        async for line in response.content:
                            line_str = line.decode('utf-8').strip()
                            if line_str.startswith('data: '):
                                try:
                                    result = json.loads(line_str[6:])
                                    logger.debug(f"✅ Tool response: {json.dumps(result, indent=2)}")
                                    
                                    if 'result' in result:
                                        # Check if there's an error in result structure
                                        if result['result'].get('isError', False):
                                            error_text = result['result']['content'][0]['text']
                                            logger.error(f"❌ Tool error: {error_text}")
                                            return {"success": False, "error": f"Tool error: {error_text}"}
                                        result_found = True
                                        return {
                                            "success": True,
                                            "result": result['result'],
                                            "tool_used": tool_name,
                                            "transport": "mcp_http"
                                        }
                                    elif 'error' in result:
                                        logger.error(f"❌ MCP error: {result['error']}")
                                        return {"success": False, "error": f"MCP server error: {result['error']}"}
                                    else:
                                        logger.warning(f"⚠️ Unexpected MCP response: {result}")
                                        result_found = True
                                        return {
                                            "success": True,
                                            "result": result,
                                            "tool_used": tool_name,
                                            "transport": "mcp_http"
                                        }
                                except json.JSONDecodeError as e:
                                    logger.debug(f"Skipping non-JSON SSE line: {line_str}")
                                    continue
                            elif line_str == '' and result_found:
                                # Empty line after result - end of SSE stream
                                break
                        
                        if not result_found:
                            return {"success": False, "error": "No valid response received from MCP server"}
                            
                    else:
                        error_text = await response.text()
                        logger.error(f"❌ Tool call HTTP error {response.status}: {error_text}")
                        return {"success": False, "error": f"Tool call HTTP error {response.status}: {error_text}"}
                        
            except aiohttp.ClientError as e:
                logger.error(f"❌ Connection error to MCP server: {e}")
                return {"success": False, "error": f"Cannot connect to Qdrant MCP server at {self.server_url}: {e}"}
            except Exception as e:
                logger.error(f"❌ Unexpected error in MCP call: {e}")
                return {"success": False, "error": str(e)}
    
    async def _semantic_search(self, query: str, collection: str, limit: int, score_threshold: float, filters: Optional[Dict] = None) -> Dict[str, Any]:
        """High-level semantic search with automatic embedding generation."""
        try:
            # 1. Generate embedding for query
            embedding_result = await self._generate_embedding(query)
            if not embedding_result.get("success", False):
                return embedding_result
            
            query_vector = embedding_result["embedding"]
            
            # 2. Perform vector search
            search_params = {
                "collection_name": collection,
                "query_vector": query_vector,
                "limit": limit,
                "score_threshold": score_threshold
            }
            
            # Add filters if provided
            if filters:
                search_params["filters"] = filters
                
            search_result = await self._call_mcp_tool("search_vectors", search_params)
            
            # 3. Enhance result with query info
            if search_result.get("success", False):
                search_result["query"] = query
                search_result["collection"] = collection
                search_result["search_type"] = "semantic_vector_search"
            
            return search_result
            
        except Exception as e:
            logger.error(f"❌ Error in semantic search: {e}")
            return {
                "success": False,
                "error": str(e),
                "query": query,
                "collection": collection
            }
    
    async def _generate_embedding(self, text: str) -> Dict[str, Any]:
        """Generate embedding using OpenAI-compatible client."""
        if not self.embedding_client:
            return {
                "success": False,
                "error": "No embedding client available"
            }
        
        try:
            logger.debug(f"🔄 Generating embedding for: '{text[:100]}...'")
            
            response = await self.embedding_client.embeddings.create(
                input=text,
                model=self.embedding_model
            )
            
            if response.data and len(response.data) > 0:
                embedding = response.data[0].embedding
                logger.debug(f"✅ Embedding generated, dimensions: {len(embedding)}")
                
                return {
                    "success": True,
                    "embedding": embedding,
                    "model": self.embedding_model,
                    "dimensions": len(embedding)
                }
            else:
                return {
                    "success": False,
                    "error": "No embedding data received"
                }
                
        except Exception as e:
            logger.error(f"❌ Error generating embedding: {e}")
            return {
                "success": False,
                "error": str(e)
            }
