#!/usr/bin/env python3
"""
DWH Assistant - Data Warehouse Assistant
========================================

This assistant is an AI agent that:
1. Processes data warehouse (DWH) queries
2. Communicates with external MCP Qdrant server for vector search
3. Provides intelligent responses in Czech language
4. Integrates with MySQL, Redmine API and SMTP for advanced features

DWH Assistant Architecture:
- MCP Qdrant server: external server for vector search
- DWH Assistant: main AI agent for query processing
- Database integrations: MySQL, Redmine, SMTP (future implementation)
"""

from __future__ import annotations
import asyncio
import os
import time
import logging
import json
from typing import Dict, List, Optional, Any, Set
from dataclasses import dataclass, field
from contextlib import AsyncExitStack, asynccontextmanager
from collections.abc import AsyncIterator

# FastAPI for REST API
from fastapi import FastAPI, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field
import uvicorn

# MCP Types (stdio clients removed - using HTTP only)
from mcp import types as mcp_types

# PydanticAI for intelligent orchestration
from pydantic_ai import Agent, RunContext
from pydantic_ai.models.openai import OpenAIModel
from openai import AsyncOpenAI
import httpx

# Configuration
from dotenv import load_dotenv
import yaml

# === CONFIGURATION ===
load_dotenv()

# Global configuration
DEFAULT_INCLUDE_RAW_DATA = os.getenv('INCLUDE_RAW_DATA', 'false').lower() == 'true'
DEBUG_MODE = os.getenv('DEBUG_MODE', 'false').lower() == 'true'

# Create logs folder if it doesn't exist
os.makedirs("logs", exist_ok=True)

# Logging configuration with file rotation
from logging.handlers import RotatingFileHandler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        # File handler with rotation
        RotatingFileHandler(
            "logs/dwh_assistant.log", 
            maxBytes=10*1024*1024,  # 10MB
            backupCount=5
        ),
        # Console handler
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# === DATA MODELS ===

@dataclass
class MCPServerConfig:
    """MCP server configuration"""
    name: str
    description: str
    command: str
    args: List[str]
    env: Dict[str, str]
    capabilities: List[str]  # what server can do ["tools", "resources", "prompts"]
    priority: int = 1  # priority for server selection

@dataclass 
class ServerConnection:
    """Active connection to MCP server (HTTP only)"""
    config: MCPServerConfig
    session: Any  # HTTP session placeholder
    tools: List[mcp_types.Tool]
    resources: List[mcp_types.Resource] 
    prompts: List[mcp_types.Prompt]
    
class QueryRequest(BaseModel):
    text: str = Field(..., description="User query")
    context: Optional[Dict[str, Any]] = Field(None, description="Query context")
    prefer_servers: Optional[List[str]] = Field(None, description="Preferred servers")
    include_raw_data: bool = Field(default_factory=lambda: DEFAULT_INCLUDE_RAW_DATA, description=f"Include raw response data for debugging (default: {DEFAULT_INCLUDE_RAW_DATA})")
    
class ServerCapabilities(BaseModel):
    tools: List[str]
    resources: List[str] 
    prompts: List[str]
    
class ServerStatus(BaseModel):
    id: str
    name: str
    status: str
    capabilities: ServerCapabilities
    last_used: Optional[str] = None

# === INTELLIGENT ORCHESTRATOR ===

class IntelligentOrchestrator:
    """
    Intelligent MCP orchestrator implementing full MCP standard.
    
    Functions as AI agent that:
    - Analyzes user queries
    - Decides which MCP servers to use
    - Orchestrates calls to multiple servers simultaneously
    - Composes final response from multiple sources
    - Utilizes MCP primitives (tools, resources, prompts, sampling)
    """
    
    def __init__(self):
        self.connections: Dict[str, ServerConnection] = {}
        self.exit_stack = AsyncExitStack()
        
        # AI Agent for orchestration  
        self.ai_agent: Optional[Agent] = None
        self.composition_agent: Optional[Agent] = None
        self.openai_client: Optional[AsyncOpenAI] = None
        self.embedding_model_name: Optional[str] = None
        
        # MCP servers - všechny jako HTTP kontejnery
        self.server_configs = {
            "qdrant_server": MCPServerConfig(
                name="Qdrant Vector Database",
                description="Vector database search, embeddings, semantic search, DWH documentation, serial info, delivery lists, product data",
                command="http",  # HTTP MCP kontejner
                args=[os.getenv('QDRANT_MCP_URL', 'http://qdrant-mcp-server:8083/mcp/')],
                env=os.environ.copy(),
                capabilities=["tools", "resources", "prompts"],
                priority=1
            ),
            # Další servery budou také HTTP kontejnery (TODO: implementovat)
            "mysql_server": MCPServerConfig(
                name="MySQL Database", 
                description="SQL queries, database operations, structured data",
                command="http",  # HTTP MCP kontejner
                args=[os.getenv('MYSQL_MCP_URL', 'http://mysql-mcp-server:8084/mcp/')],
                env=os.environ.copy(),
                capabilities=["tools", "resources"],
                priority=1
            ),
            "http_server": MCPServerConfig(
                name="HTTP Client",
                description="HTTP requests, API calls, web scraping",
                command="http",  # HTTP MCP kontejner
                args=[os.getenv('HTTP_MCP_URL', 'http://http-mcp-server:8085/mcp/')],
                env=os.environ.copy(),
                capabilities=["tools"],
                priority=2
            ),
            "file_server": MCPServerConfig(
                name="File System",
                description="File reading, file operations, documents",
                command="http",  # HTTP MCP kontejner
                args=[os.getenv('FILE_MCP_URL', 'http://file-mcp-server:8086/mcp/')],
                env=os.environ.copy(),
                capabilities=["resources", "tools"],
                priority=1
            )
        }
        
    async def initialize(self):
        """Initialize orchestrator and AI agent"""
        logger.info("Initializing intelligent MCP orchestrator...")
        
        # OpenAI client for AI agent and embeddings
        self.openai_client = AsyncOpenAI(
            base_url=os.getenv('OPENAI_BASE_URL'),
            api_key=os.getenv('OPENAI_API_KEY'),
            timeout=httpx.Timeout(60.0, connect=5.0)
        )
        
        # Embedding model configuration
        self.embedding_model_name = os.getenv('EMBEDDING_MODEL', 'cohere.embed-multilingual-v3')
        logger.info(f"Embedding model: {self.embedding_model_name}")
        logger.info(f"Default include raw data: {DEFAULT_INCLUDE_RAW_DATA}")
        
        # Load system message from configuration
        self.system_message = await self._load_system_message()
        logger.info("System message for AI composition loaded")
        
        # AI Agent for intelligent orchestration
        openai_model = OpenAIModel(os.getenv('OPENAI_MODEL_NAME', 'gpt-4'))
        
        orchestration_instructions = """
        You are an intelligent MCP orchestrator. Your task is:

        1. **Analyze user queries** and decide which MCP servers are needed
        2. **Optimize calls** - call servers in parallel where possible
        3. **Compose responses** from multiple sources into coherent answer
        4. **Utilize MCP primitives** - tools for actions, resources for data, prompts for templates

        **Available MCP servers:**
        - qdrant_server: Vector search, embeddings, semantic queries, DWH documentation, serial info, delivery lists, product data
        - mysql_server: SQL database, structured data, relational queries (only for direct SQL needs)
        - http_server: HTTP calls, API requests, web data
        - file_server: File system, documents, local files

        **Decision strategy:**
        - For DWH queries (serial info, delivery lists, products, procedures) use qdrant_server
        - For semantic search and "how-to" questions use qdrant_server
        - For direct SQL database operations use mysql_server
        - For external data use http_server
        - For local files use file_server
        - You can combine multiple servers for complex queries

        **Important:** DWH-related queries (SERIAL_INFO, dodací listy, výrobky, návody, postupy) should ALWAYS use qdrant_server first.

        **Output:**
        Always return structured response with information about which servers you used and why.
        """
        
        self.ai_agent = Agent(
            openai_model,
            client=self.openai_client,
            instructions=orchestration_instructions
        )
        
        # Separate agent for response composition (without orchestration metadata)
        self.composition_agent = Agent(
            openai_model,
            client=self.openai_client,
            instructions="You are a helpful assistant that provides clear, informative responses in Czech language. Format your response in Markdown. Do not include metadata or technical details about servers or orchestration."
        )
        
        logger.info("AI agents for orchestration and composition initialized")
        
    async def connect_to_server(self, server_id: str) -> ServerConnection:
        """Connect to MCP server and get its capabilities (HTTP only)"""
        if not server_id or not server_id.strip():
            raise ValueError(f"Invalid server ID: '{server_id}'")
        if server_id not in self.server_configs:
            available_servers = list(self.server_configs.keys())
            raise ValueError(f"Unknown server: '{server_id}'. Available servers: {available_servers}")
        config = self.server_configs[server_id]
        logger.info(f"Connecting to MCP server: {config.name}")
        # Pouze HTTP MCP servery, subprocess logika odstraněna
        from dataclasses import dataclass
        @dataclass
        class MockSession:
            def __init__(self, base_url):
                self.base_url = base_url
            async def call_tool(self, tool_name, params):
                return {"error": "Use enhanced_qdrant_search for HTTP MCP communication"}
        connection = ServerConnection(
            config=config,
            session=MockSession(config.args[0]),  # args[0] je HTTP URL
            tools=[],  # HTTP MCP capabilities lze případně načíst později
            resources=[],
            prompts=[]
        )
        self.connections[server_id] = connection
        logger.info(f"HTTP MCP server connection established: {config.name}")
        return connection
        
    async def analyze_query_and_select_servers(self, query: str, context: Optional[Dict] = None) -> List[str]:
        """
        Intelligent query analysis and selection of appropriate MCP servers using AI agent.
        
        Args:
            query: User query
            context: Additional context
            
        Returns:
            List of server IDs to use
        """
        if not self.ai_agent:
            # Fallback - simple heuristics
            return self._simple_server_selection(query)
        
        try:
            # Prepare prompt for AI agent
            server_descriptions = []
            for server_id, config in self.server_configs.items():
                server_descriptions.append(f"- {server_id}: {config.description}")
            
            analysis_prompt = f"""
Analyze the following user query and decide which MCP servers should be used.

User query: "{query}"

Available MCP servers:
{chr(10).join(server_descriptions)}

Context: {context if context else "Not available"}

Respond as JSON list of server IDs that should be used. For example:
["qdrant_server", "mysql_server"]

RULES for server selection:
1. QDRANT_SERVER: Vector databases, embeddings, semantic search, collections, similarity
   - Keywords: "collection", "vector database", "similar", "semantic", "embedding"
   - IMPORTANT: "collections in database" = Qdrant collections (not MySQL tables!)

2. MYSQL_SERVER: SQL queries, relational databases, structured data, tables
   - Keywords: "SQL", "table", "SELECT", "JOIN", "WHERE", "relational database"
   - IMPORTANT: Only for explicit SQL operations!

3. HTTP_SERVER: HTTP requests, API calls, web scraping
   - Keywords: "HTTP", "API", "web", "download", "request"

4. FILE_SERVER: Working with files and documents
   - Keywords: "file", "document", "read", "write", "file"

WARNING: "collections" in database context usually means Qdrant collections, not MySQL tables!

Return only JSON list without additional text.
"""
            
            # Call AI agent 
            response = await self.ai_agent.run(analysis_prompt)
            
            # Parse response
            import json
            try:
                selected_servers = json.loads(response.data)
                if isinstance(selected_servers, list):
                    # Validate that servers exist
                    valid_servers = [s for s in selected_servers if s in self.server_configs]
                    if valid_servers:
                        logger.info(f"AI agent selected servers: {valid_servers}")
                        return valid_servers
            except (json.JSONDecodeError, AttributeError):
                logger.warning("AI agent did not return valid JSON")
            
        except Exception as e:
            logger.error(f"Error in AI query analysis: {e}")
        
        # Fallback to simple selection
        return self._simple_server_selection(query)
    
    def _simple_server_selection(self, query: str) -> List[str]:
        """
        Simple heuristics for server selection without AI agent.
        """
        query_lower = query.lower()
        selected = []
        
        # Keywords for different servers
        # Qdrant servers - vector databases, collections, search, DWH operations
        if any(keyword in query_lower for keyword in [
            # Basic search terms
            "search", "find", "podobn", "sémantick", "vector", "embedding",
            "kolekc", "qdrant", "vektorov", "seznam", "list", "dostupn",
            
            # Czech question words and search verbs  
            "jak", "co", "jaké", "kde", "proč", "když", "dohledat", "hledat",
            "najít", "vyhledat", "vyhledávání", "nalezení", "způsob", "postup",
            
            # DWH specific operations
            "porovnat", "porovnání", "analýza", "efektivně", "používat", "pracovat",
            "export", "exportovat", "vyhnout", "problém", "objemy", "velké",
            
            # DWH data concepts
            "serial_info", "sériová", "sériových", "čísel", "dodací", "listy",
            "výrobky", "produkty", "skupiny", "schránka", "clipboard", "dmx",
            "zabalené", "warehouse", "dwh", "informace", "data",
            
            # Existing keywords
            "report", "ctr", "component", "measurement", "expedic", "sériov", 
            "serial", "dodac", "návod", "instrukce",
            
            # Comparison and analysis keywords
            "mezi", "dvěma", "optimální", "rychlý", "efektivní", "jakým"
        ]):
            selected.append("qdrant_server")
            
        # MySQL servers - structured queries, SQL
        if any(keyword in query_lower for keyword in ["sql", "tabulka", "select", "mysql", "join", "where"]):
            selected.append("mysql_server")
            
        # HTTP servers - web APIs
        if any(keyword in query_lower for keyword in ["http", "api", "web", "download", "request", "url"]):
            selected.append("http_server")
            
        # File servers - file operations
        if any(keyword in query_lower for keyword in ["file", "soubor", "dokument", "read", "write"]):
            selected.append("file_server")
        
        # Default: use qdrant for semantic search
        if not selected:
            selected.append("qdrant_server")
            
        logger.info(f"Simple server selection: {selected}")
        return selected
            
    def _format_available_servers(self) -> str:
        """Format list of available servers for AI agent"""
        server_info = []
        for server_id, config in self.server_configs.items():
            status = "connected" if server_id in self.connections else "disconnected"
            server_info.append(f"- {server_id}: {config.description} ({status})")
        return "\n".join(server_info)
        
    async def orchestrate_query(self, query: str, context: Optional[Dict] = None, prefer_servers: Optional[List[str]] = None, include_raw_data: bool = False) -> Dict[str, Any]:
        """
        Main orchestration logic - intelligent query processing
        
        Args:
            query: User query text
            context: Optional context information
            prefer_servers: Optional list of preferred servers
            include_raw_data: Whether to include raw response data in output (default: False)
        """
        logger.info(f"Orchestrating query: {query}")
        
        # 1. Query analysis and server selection
        if prefer_servers:
            # Filter empty strings and non-existent servers
            valid_preferred_servers = [
                server for server in prefer_servers 
                if server and server.strip() and server in self.server_configs
            ]
            if valid_preferred_servers:
                selected_servers = valid_preferred_servers
                logger.info(f"Using preferred servers: {selected_servers}")
            else:
                logger.warning(f"None of preferred servers are valid: {prefer_servers}")
                selected_servers = await self.analyze_query_and_select_servers(query, context)
        else:
            selected_servers = await self.analyze_query_and_select_servers(query, context)
            
        logger.info(f"Selected servers: {selected_servers}")
        
        # 2. Ensure connection to selected servers
        for server_id in selected_servers:
            if server_id not in self.connections:
                await self.connect_to_server(server_id)
                
        # 3. Parallel server calls as needed
        tasks = []
        for server_id in selected_servers:
            task = self._query_server(server_id, query, context)
            tasks.append(task)
            
        # Run in parallel
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # 4. Compose final response
        final_response = await self._compose_final_response(query, selected_servers, results, include_raw_data)
        
        return final_response
        
    async def _query_server(self, server_id: str, query: str, context: Optional[Dict]) -> Dict[str, Any]:
        """Call specific MCP server with intelligent tool selection"""
        connection = self.connections[server_id]
        
        try:
            # Intelligent tool selection based on server and query
            tool_to_use = None
            params = {}
            
            if server_id == "qdrant_server":
                # Intelligent tool selection based on query type
                query_lower = query.lower()
                
                # 1. Text search - PRIORITIZE SEARCH FIRST
                if any(word in query_lower for word in [
                    "hledej", "search", "find", "najdi", "vyhledej", "dohledat", "vyhledat",
                    "jak", "co", "jaké", "kde", "proč", "když", "způsob", "postup",
                    "report", "dohledávk", "ctr", "component", "measurement", "expedic", 
                    "sériov", "serial", "dodac", "výrobky", "produkty", "porovnat",
                    "clipboard", "schránka", "export", "efektivně", "pracovat"
                ]):
                    # Use new enhanced search method with embeddings
                    collection_name = self._extract_collection_name_from_query(query)
                    enhanced_result = await self.enhanced_qdrant_search(
                        query_text=query,
                        collection_name=collection_name,
                        limit=5,
                        score_threshold=0.3  # Reduced from 0.7 to 0.3
                    )
                    
                    # Return result directly without additional MCP server call
                    return {
                        "server_id": server_id,
                        "success": True,
                        "result": enhanced_result,
                        "tool_used": "enhanced_qdrant_search",
                        "tool_description": "Advanced semantic search with automatic embedding generation"
                    }
                
                # 2. Information about specific collection - ONLY if very specific
                elif any(phrase in query_lower for phrase in [
                    "info o kolekci", "informace o kolekci", "detail kolekce", "popis kolekce", 
                    "collection info", "collection detail", "vlastnosti kolekce", "konfigurace kolekce"
                ]):
                    info_tool = next((t for t in connection.tools if t.name == "get_collection_info"), None)
                    if info_tool:
                        tool_to_use = info_tool
                        # Try to extract collection name from query
                        collection_name = self._extract_collection_name_from_query(query)
                        params = {"collection_name": collection_name}
                
                # 3. List collections - ONLY for pure collection listing
                elif any(phrase in query_lower for phrase in ["seznam kolekcí", "list collections", "jaké kolekce", "které kolekce", "dostupné kolekce"]) and not any(word in query_lower for word in ["jak", "co", "kde", "proč", "dohledat", "hledat"]):
                    # Use HTTP MCP communication directly
                    collections_result = await self.list_collections_via_mcp()
                    
                    # Return result directly
                    return {
                        "server_id": server_id,
                        "success": True,
                        "result": collections_result,
                        "tool_used": "list_collections_via_mcp",
                        "tool_description": "List all Qdrant collections via HTTP MCP"
                    }
                
                # 4. Fallback to list_collections for general queries
                if not tool_to_use:
                    # If we don't detect specific query, try enhanced search first
                    if any(word in query_lower for word in ["dwh", "kolekc", "collection", "dohledávk", "report", "ctr"]):
                        collection_name = self._extract_collection_name_from_query(query)
                        enhanced_result = await self.enhanced_qdrant_search(
                            query_text=query,
                            collection_name=collection_name,
                            limit=5,
                            score_threshold=0.3  # Reduced from 0.7 to 0.3
                        )
                        
                        return {
                            "server_id": server_id,
                            "success": True,
                            "result": enhanced_result,
                            "tool_used": "enhanced_qdrant_search_fallback",
                            "tool_description": "Fallback semantic search with automatic embedding generation"
                        }
                    
                    # Otherwise use list_collections
                    list_tool = next((t for t in connection.tools if t.name == "list_collections"), None)
                    if list_tool:
                        tool_to_use = list_tool
                        params = {}
                    else:
                        # Another fallback to search_text
                        search_text_tool = next((t for t in connection.tools if t.name == "search_text"), None)
                        if search_text_tool:
                            tool_to_use = search_text_tool
                            params = {
                                "collection_name": "dwh",
                                "query_text": query,
                                "limit": 5,
                                "score_threshold": 0.7
                            }
            
            # Fallback - use first available tool
            if not tool_to_use and connection.tools:
                tool_to_use = connection.tools[0]
                logger.info(f"Using fallback tool: {tool_to_use.name}")
                
                # General parameters for unknown tools
                if "query" in str(tool_to_use.inputSchema):
                    params = {"query": query}
                elif "question" in str(tool_to_use.inputSchema):
                    params = {"question": query}
                else:
                    params = {"text": query}  # another fallback
            
            if not tool_to_use:
                return {
                    "server_id": server_id,
                    "success": False,
                    "error": "No available tools on server"
                }
                
            logger.info(f"Calling tool {tool_to_use.name} on server {server_id} with parameters: {params}")
                    
            result = await connection.session.call_tool(tool_to_use.name, params)
            
            return {
                "server_id": server_id,
                "tool_used": tool_to_use.name,
                "success": True,
                "result": result.content[0].text if result.content else None,
                "raw_result": result,
                "metadata": {
                    "server_name": connection.config.name,
                    "tool_description": tool_to_use.description,
                    "parameters_used": params
                }
            }
                
        except Exception as e:
            logger.error(f"Error calling server {server_id}: {e}")
            return {
                "server_id": server_id,
                "success": False,
                "error": str(e)
            }
            
    async def _compose_final_response(self, original_query: str, servers_used: List[str], server_results: List[Any], include_raw_data: bool = False) -> Dict[str, Any]:
        """Compose final response from results of all servers"""
        
        successful_results = []
        errors = []
        
        for result in server_results:
            if isinstance(result, Exception):
                errors.append(str(result))
            elif isinstance(result, dict) and result.get("success"):
                successful_results.append(result)
            elif isinstance(result, dict):
                errors.append(result.get("error", "Unknown error"))
                
        if not successful_results:
            return {
                "success": False,
                "error": "No server returned successful response",
                "errors": errors
            }            # Intelligent composition using AI agent
        primary_result = successful_results[0]
        raw_response = primary_result["result"]
        
        # For Qdrant servers use AI composition
        if (primary_result["server_id"] == "qdrant_server" and 
            isinstance(raw_response, dict) and 
            "results" in raw_response):
            
            logger.info("Using AI composition for Qdrant results")
            try:
                # AI composition of response according to system message
                intelligent_response = await self.compose_intelligent_response(
                    original_query, raw_response
                )
                
                # Build response based on include_raw_data flag
                response = {
                    "success": True,
                    "response": intelligent_response,
                    "composition_type": "ai_intelligent",
                    "orchestration_info": {
                        "servers_used": servers_used,
                        "primary_server": primary_result["server_id"],
                        "total_servers_called": len(server_results),
                        "successful_calls": len(successful_results),
                        "errors": errors if errors else None
                    },
                    "metadata": {
                        "query": original_query,
                        "response_size": len(str(intelligent_response)),
                        "timestamp": str(asyncio.get_event_loop().time())
                    }
                }
                
                # Only include raw data if requested (for debugging)
                if include_raw_data:
                    response["raw_response"] = raw_response
                    response["metadata"]["server_details"] = [r.get("metadata", {}) for r in successful_results]
                
                return response
                
            except Exception as e:
                logger.error(f"Error in AI composition, using fallback: {e}")
                # Fallback to original raw response
        
        # Fallback - original raw response
        return {
            "success": True,
            "response": raw_response,
            "composition_type": "raw_fallback", 
            "orchestration_info": {
                "servers_used": servers_used,
                "primary_server": primary_result["server_id"],
                "total_servers_called": len(server_results),
                "successful_calls": len(successful_results),
                "errors": errors if errors else None
            },
            "metadata": {
                "query": original_query,
                "server_details": [r.get("metadata", {}) for r in successful_results]
            }
        }
        
    async def get_server_status(self) -> Dict[str, ServerStatus]:
        """Get status of all servers"""
        status = {}
        
        for server_id, config in self.server_configs.items():
            connection = self.connections.get(server_id)
            
            if connection:
                capabilities = ServerCapabilities(
                    tools=[t.name for t in connection.tools],
                    resources=[r.name for r in connection.resources],
                    prompts=[p.name for p in connection.prompts]
                )
                status[server_id] = ServerStatus(
                    id=server_id,
                    name=config.name,
                    status="connected",
                    capabilities=capabilities
                )
            else:
                status[server_id] = ServerStatus(
                    id=server_id, 
                    name=config.name,
                    status="disconnected",
                    capabilities=ServerCapabilities(tools=[], resources=[], prompts=[])
                )
                
        return status
        
    async def _load_system_message(self) -> str:
        """
        Load system message from config.yaml
        
        Returns:
            System message for AI response composition
        """
        try:
            config_path = "config.yaml"
            if os.path.exists(config_path):
                import yaml
                with open(config_path, 'r', encoding='utf-8') as f:
                    config = yaml.safe_load(f)
                    return config.get('llm_system_message', '')
            else:
                logger.warning(f"Configuration file {config_path} not found")
                return self._get_default_system_message()
        except Exception as e:
            logger.error(f"Error loading system message: {e}")
            return self._get_default_system_message()

    def _get_default_system_message(self) -> str:
        """Fallback system message if cannot load from configuration"""
        return """
        You are an assistant for data warehouse (DWH) queries. Always respond in Markdown, in the language of the query, concisely and accurately.
        
        ### Instructions:
        - **Output**: Provide response in natural language with information from search.
        - **Links**: Display all links from metadata as clickable in Markdown.
        - **Images**: Include images from metadata as ![description](URL).
        - **Data protection**: Do not display internal details.
        """

    async def cleanup(self):
        """Close all connections"""
        logger.info("Closing all MCP connections...")
        await self.exit_stack.aclose()
        if self.openai_client:
            await self.openai_client.close()
        logger.info("Cleanup completed")

    def _extract_collection_name_from_query(self, query: str) -> str:
        """
        Extract collection name from user query.
        
        Args:
            query: User query
            
        Returns:
            Collection name or default
        """
        import re
        
        query_lower = query.lower()
        
        # Known collections from previous tests
        known_collections = [
            "qdrant-doc", "vision", "ipmanagement", "imt", "mes", 
            "mespohotovost", "default_collection", "ict", "dwh", "test"
        ]
        
        # Search for collection names in query
        for collection in known_collections:
            if collection.lower() in query_lower:
                return collection
                
        # If we find "collection X" or "kolekci X"
        patterns = [
            r"kolekc[ie]?\s+([a-zA-Z0-9_-]+)",
            r"collection\s+([a-zA-Z0-9_-]+)",
            r"o\s+kolekci\s+([a-zA-Z0-9_-]+)",
            r"about\s+collection\s+([a-zA-Z0-9_-]+)"
        ]
        
        for pattern in patterns:
            match = re.search(pattern, query_lower)
            if match:
                return match.group(1)
        
        # Default fallback
        return "dwh"

    async def generate_embedding(self, text: str) -> List[float]:
        """
        Generate embedding vector from text query.
        
        Args:
            text: Text query for conversion to embedding
            
        Returns:
            List of floats representing embedding vector
            
        Raises:
            Exception: If embedding generation fails
        """
        if not self.openai_client:
            raise Exception("OpenAI client is not initialized")
            
        if not self.embedding_model_name:
            raise Exception("Embedding model is not configured")
            
        logger.debug(f"Generating embedding for text: '{text[:100]}...'")
        
        try:
            embedding_response = await self.openai_client.embeddings.create(
                input=text,
                model=self.embedding_model_name,
            )
            
            if not embedding_response.data:
                raise Exception("Embedding response contains no data")
                
            if len(embedding_response.data) != 1:
                raise Exception(f"Expected 1 embedding, received {len(embedding_response.data)}")
                
            embedding_vector = embedding_response.data[0].embedding
            logger.debug(f"Successfully generated embedding (length: {len(embedding_vector)})")
            
            return embedding_vector
            
        except Exception as e:
            logger.error(f"Error generating embedding for '{text}': {e}")
            raise Exception(f"Failed to generate embedding for query: {str(e)}")

    async def call_mcp_tool_properly(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """
        Správné volání MCP tool podle fungujícího testu z MCP serveru.
        Implementuje plný MCP protokol se session management.
        """
        import uuid
        
        mcp_url = os.getenv('QDRANT_MCP_URL', 'http://qdrant-mcp-server:8083/mcp/')
        # Ensure URL ends with / as required by MCP server
        if not mcp_url.endswith('/'):
            mcp_url = mcp_url + '/'
        
        session_id = str(uuid.uuid4())
        
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                # 1. Initialize session
                init_payload = {
                    "jsonrpc": "2.0", 
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {"tools": {}},
                        "clientInfo": {"name": "dwh-assistant", "version": "2.1.0"}
                    }
                }
                
                headers = {
                    "Content-Type": "application/json",
                    "Accept": "application/json, text/event-stream"
                }
                
                # Initialize with streaming
                async with client.stream("POST", mcp_url, json=init_payload, headers=headers) as response:
                    content = b""
                    async for chunk in response.aiter_bytes():
                        content += chunk
                    
                    # Parse SSE response
                    for line in content.decode('utf-8').split('\n'):
                        if line.startswith('data: '):
                            init_result = json.loads(line[6:])
                            break
                
                # Get session ID from headers
                if "mcp-session-id" in response.headers:
                    session_id = response.headers["mcp-session-id"]
                
                # 2. Send initialized notification
                notif_payload = {"jsonrpc": "2.0", "method": "notifications/initialized"}
                headers["Mcp-Session-Id"] = session_id
                await client.post(mcp_url, json=notif_payload, headers=headers)
                
                # 3. Call tool
                tool_payload = {
                    "jsonrpc": "2.0",
                    "id": 2, 
                    "method": "tools/call",
                    "params": {
                        "name": tool_name,
                        "arguments": arguments
                    }
                }
                
                # Tool call with streaming
                async with client.stream("POST", mcp_url, json=tool_payload, headers=headers) as response:
                    content = b""
                    async for chunk in response.aiter_bytes():
                        content += chunk
                    
                    # Parse SSE response
                    for line in content.decode('utf-8').split('\n'):
                        if line.startswith('data: '):
                            result = json.loads(line[6:])
                            
                            if "result" in result:
                                if result["result"].get("isError", False):
                                    error_text = result["result"]["content"][0]["text"]
                                    return {"error": f"MCP tool error: {error_text}"}
                                else:
                                    content_data = result["result"]["content"][0]["text"]
                                    try:
                                        # Try to parse as JSON
                                        return json.loads(content_data)
                                    except:
                                        return {"result": content_data}
                            elif "error" in result:
                                return {"error": f"MCP protocol error: {result['error']}"}
                            break
                    
                    return {"error": "No valid response received"}
                
        except Exception as e:
            logger.error(f"Error in MCP tool call: {e}")
            return {"error": f"MCP communication failed: {str(e)}"}

    async def list_qdrant_collections(self) -> Dict[str, Any]:
        """List Qdrant collections using proper MCP protocol"""
        return await self.call_mcp_tool_properly("list_collections", {})

    async def enhanced_qdrant_search(self, query_text: str, collection_name: str = "dwh", limit: int = 5, score_threshold: float = 0.3) -> Dict[str, Any]:
        """
        Advanced Qdrant search with automatic embedding generation using proper MCP protocol.
        """
        try:
            # Try vector search first
            try:
                embedding_vector = await self.generate_embedding(query_text)
                logger.debug("Using vector search with embeddings")
                
                result = await self.call_mcp_tool_properly("search_vectors", {
                    "collection_name": collection_name,
                    "query_vector": embedding_vector,
                    "limit": limit,
                    "score_threshold": score_threshold
                })
                
                if "error" not in result:
                    return result
                    
            except Exception as e:
                logger.warning(f"Vector search failed: {e}. Fallback to text search.")
            
            # Fallback to text search
            result = await self.call_mcp_tool_properly("search_text", {
                "collection_name": collection_name,
                "query_text": query_text,
                "limit": limit
            })
            
            return result
            
        except Exception as e:
            logger.error(f"Error in enhanced_qdrant_search: {e}")
            return {
                "error": f"Search failed: {str(e)}",
                "query": query_text,
                "collection": collection_name,
                "suggestion": "Check Qdrant server connection and MCP protocol"
            }

    async def compose_intelligent_response(self, query: str, search_results: Dict[str, Any]) -> str:
        """
        Compose intelligent response from search results using AI.
        
        Args:
            query: Original user query
            search_results: Raw search results from MCP server
            
        Returns:
            AI-composed intelligent response
        """
        try:
            # Prepare context for AI composition
            results_text = ""
            if "results" in search_results and search_results["results"]:
                for i, result in enumerate(search_results["results"][:3], 1):  # Limit to top 3 results
                    payload = result.get("payload", {})
                    text = payload.get("text", "")
                    links = payload.get("links", [])
                    
                    results_text += f"\n--- Vysledek {i} ---\n"
                    results_text += f"Text: {text[:500]}...\n"  # Limit text length
                    
                    if links:
                        results_text += "Odkazy:\n"
                        for link in links:
                            results_text += f"- [{link.get('text', 'Odkaz')}]({link.get('url', '#')})\n"
            
            # Use system message from config for AI composition
            composition_prompt = f"""
{self.system_message}

Uzivatelsky dotaz: {query}

Nalezene informace:
{results_text}

Vytvorte prirozenou odpoved v cestine, ktera obsahuje:
1. Shrnuti nalezenych informaci
2. Vsechny relevantni odkazy jako klikatelne Markdown odkazy
3. Prakticke rady nebo dalsi kroky, pokud jsou relevantni
4. Formatovani v Markdownu pro lepsi citelnost
"""

            # Use AI composition agent
            if hasattr(self, 'composition_agent') and self.composition_agent:
                response = await self.composition_agent.run(composition_prompt)
                return response.data if hasattr(response, 'data') else str(response)
            else:
                # Fallback to simple structured response
                return self._create_fallback_response(query, search_results)
                
        except Exception as e:
            logger.error(f"Error in AI composition: {e}")
            return self._create_fallback_response(query, search_results)
    
    def _create_fallback_response(self, query: str, search_results: Dict[str, Any]) -> str:
        """Create structured fallback response when AI composition fails"""
        response = f"# Vysledky vyhledavani pro: {query}\n\n"
        
        if "results" in search_results and search_results["results"]:
            for i, result in enumerate(search_results["results"][:3], 1):
                payload = result.get("payload", {})
                text = payload.get("text", "")
                links = payload.get("links", [])
                
                response += f"## Vysledek {i}\n\n"
                response += f"{text[:300]}...\n\n"
                
                if links:
                    response += "**Odkazy:**\n"
                    for link in links:
                        link_text = link.get('text', 'Odkaz')
                        link_url = link.get('url', '#')
                        response += f"- [{link_text}]({link_url})\n"
                    response += "\n"
        else:
            response += "Bohuzel nebyly nalezeny zadne relevantni vysledky.\n"
        
        return response

    async def mcp_call_with_session(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """
        Volání MCP nástroje se správným session managementem.
        
        Args:
            tool_name: Název nástroje (např. "list_collections", "search_vectors")
            arguments: Argumenty pro nástroj
            
        Returns:
            Výsledek volání nebo chyba
        """
        try:
            mcp_url = os.getenv('QDRANT_MCP_URL', 'http://qdrant-mcp-server:8083/mcp/')
            # Ensure URL ends with / as required by MCP server
            if not mcp_url.endswith('/'):
                mcp_url = mcp_url + '/'
            
            async with httpx.AsyncClient(timeout=30.0) as client:
                # 1. Initialize session
                init_response = await client.post(
                    mcp_url,
                    headers={
                        "Content-Type": "application/json",
                        "Accept": "application/json, text/event-stream"
                    },
                    json={
                        "jsonrpc": "2.0",
                        "id": 1,
                        "method": "initialize",
                        "params": {
                            "protocolVersion": "2024-11-05",
                            "capabilities": {
                                "roots": {"listChanged": True}
                            },
                            "clientInfo": {
                                "name": "dwh-assistant",
                                "version": "2.1.0"
                            }
                        }
                    }
                )
                
                if init_response.status_code != 200:
                    return {"error": f"MCP initialize failed: {init_response.status_code} {init_response.text}"}
                
                init_result = init_response.json()
                logger.debug(f"MCP initialize result: {init_result}")
                
                # 2. Call tool
                tool_response = await client.post(
                    mcp_url,
                    headers={
                        "Content-Type": "application/json",
                        "Accept": "application/json, text/event-stream"
                    },
                    json={
                        "jsonrpc": "2.0",
                        "id": 2,
                        "method": "tools/call",
                        "params": {
                            "name": tool_name,
                            "arguments": arguments
                        }
                    }
                )
                
                if tool_response.status_code != 200:
                    return {"error": f"MCP tool call failed: {tool_response.status_code} {tool_response.text}"}
                
                tool_result = tool_response.json()
                logger.debug(f"MCP tool result: {tool_result}")
                
                # Extract result
                if "result" in tool_result and "content" in tool_result["result"]:
                    content_text = tool_result["result"]["content"][0]["text"]
                    return json.loads(content_text)
                else:
                    return {"error": f"Invalid MCP response: {tool_result}"}
                    
        except Exception as e:
            logger.error(f"Error in mcp_call_with_session: {e}")
            return {"error": f"MCP call failed: {str(e)}"}

# === FASTAPI APPLICATION ===

# Global orchestrator instance
orchestrator: Optional[IntelligentOrchestrator] = None

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """FastAPI lifespan manager"""
    global orchestrator
    
    # Startup
    orchestrator = IntelligentOrchestrator()
    await orchestrator.initialize()
    logger.info("Intelligent MCP orchestrator started")
    
    try:
        yield
    finally:
        # Shutdown
        if orchestrator:
            await orchestrator.cleanup()

app = FastAPI(
    title="Intelligent MCP Orchestrator",
    description="AI-powered orchestrator for Model Context Protocol servers",
    version="2.0.0",
    lifespan=lifespan
)

# === API ENDPOINTS ===

@app.get("/")
async def root():
    """Basic information about orchestrator"""
    return {
        "message": "Intelligent MCP Orchestrator",
        "version": "2.0.0",
        "description": "AI agent for intelligent MCP server orchestration",
        "features": [
            "Automatic MCP server selection based on query",
            "Parallel calls to multiple servers",
            "Intelligent response composition", 
            "Full MCP primitives support",
            "AI-powered routing and optimization"
        ]
    }

@app.get("/servers")
async def list_servers():
    """List of all MCP servers and their status"""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="Orchestrator is not initialized")
        
    status = await orchestrator.get_server_status()
    return {"servers": status}

@app.post("/connect/{server_id}")
async def connect_server(server_id: str):
    """Connect to specific MCP server"""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="Orchestrator is not initialized")
        
    try:
        connection = await orchestrator.connect_to_server(server_id)
        return {
            "message": f"Successfully connected to server {server_id}",
            "server_name": connection.config.name,
            "capabilities": {
                "tools": len(connection.tools),
                "resources": len(connection.resources),
                "prompts": len(connection.prompts)
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Connection error: {str(e)}")

@app.post("/query")
async def intelligent_query(request: QueryRequest):
    """
    Intelligent query processing with automatic server selection
    """
    if not orchestrator:
        raise HTTPException(status_code=503, detail="Orchestrator is not initialized")
        
    try:
        result = await orchestrator.orchestrate_query(
            query=request.text,
            context=request.context,
            prefer_servers=request.prefer_servers,
            include_raw_data=request.include_raw_data
        )
        return result
        
    except Exception as e:
        logger.error(f"Error processing query: {e}")
        raise HTTPException(status_code=500, detail=f"Processing error: {str(e)}")

@app.get("/test-embedding")
async def test_embedding_api(test_text: str = "test query"):
    """Test embedding API connection and configuration"""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="Orchestrator is not initialized")
        
    try:
        embedding = await orchestrator.generate_embedding(test_text)
        return {
            "success": True,
            "text": test_text,
            "embedding_dimension": len(embedding),
            "embedding_preview": embedding[:5] if len(embedding) > 5 else embedding
        }
    except Exception as e:
        logger.error(f"Error testing embedding API: {e}")
        raise HTTPException(status_code=500, detail=f"Embedding test error: {str(e)}")

if __name__ == "__main__":
    uvicorn.run(
        "gateway:app",
        host="0.0.0.0",
        port=8090,  # Jiný port než starý gateway
        reload=False,
        log_level="info"
    )
