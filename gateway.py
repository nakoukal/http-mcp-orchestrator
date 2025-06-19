#!/usr/bin/env python3
"""
Refactored DWH Assistant Gateway - Clean Architecture
=====================================================

Simplified orchestrator that uses proper MCP client tools.
Each tool is a standardized MCP client for specific servers.

Architecture:
- Orchestrator (this file) - AI query analyzer and response composer
- Tool Manager - Manages all MCP client tools
- MCP Tools - Standardized clients for MCP servers (Qdrant, MySQL, etc.)
- MCP Servers - External containerized servers (mcp-server-qdrant, etc.)
"""

import asyncio
import json
import logging
import os
import yaml  # Přidáno pro načítání config.yaml
from contextlib import AsyncExitStack
from typing import Dict, List, Optional, Any
from dataclasses import dataclass

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
import uvicorn
from dotenv import load_dotenv

# AI Agent imports
from openai import AsyncOpenAI

# Our tool system
from tools.tool_manager import ToolManager

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Configuration
DEFAULT_INCLUDE_RAW_DATA = os.getenv('INCLUDE_RAW_DATA', 'false').lower() == 'true'


@dataclass
class AIAgentConfig:
    """Configuration for AI agents."""
    model_name: str
    base_url: str
    api_key: str
    max_tokens: int = 2000
    temperature: float = 0.7


class QueryRequest(BaseModel):
    """Query request model."""
    query: str = Field(..., description="User query to process")
    context: Optional[Dict[str, Any]] = Field(default=None, description="Optional context information")
    preferred_tools: Optional[List[str]] = Field(default=None, description="Preferred tools to use")
    collection_name: Optional[str] = Field(default=None, description="Qdrant collection name to search in (default: from QDRANT_COLLECTION_NAME env)")
    include_raw_data: bool = Field(default_factory=lambda: DEFAULT_INCLUDE_RAW_DATA, description=f"Include raw response data for debugging (default: {DEFAULT_INCLUDE_RAW_DATA})")


class DWHAssistantOrchestrator:
    """
    Simplified DWH Assistant orchestrator using clean architecture.
    
    Responsibilities:
    1. Analyze user queries with AI
    2. Select appropriate tools via Tool Manager
    3. Execute operations through tools
    4. Compose intelligent responses
    """
    
    def __init__(self):
        self.tool_manager: Optional[ToolManager] = None
        self.ai_client: Optional[AsyncOpenAI] = None
        self.embedding_client: Optional[AsyncOpenAI] = None
        self.exit_stack = AsyncExitStack()
        self._initialized = False
        
        # Načítání konfigurace z config.yaml
        self.config = self._load_config()
        
        # AI Agent configuration
        self.ai_config = AIAgentConfig(
            model_name=os.getenv('OPENAI_MODEL_NAME', os.getenv('OPENAI_MODEL', 'anthropic.claude-3-5-sonnet-20240620-v1:0')),
            base_url=os.getenv('OPENAI_BASE_URL', 'https://api.openai.com/v1'),
            api_key=os.getenv('OPENAI_API_KEY')
        )
        
        self.embedding_config = AIAgentConfig(
            model_name=os.getenv('EMBEDDING_MODEL', 'text-embedding-3-small'),
            base_url=os.getenv('OPENAI_BASE_URL', 'https://api.openai.com/v1'),
            api_key=os.getenv('OPENAI_API_KEY')
        )
    
    def _load_config(self) -> Dict[str, Any]:
        """Načte konfiguraci z config.yaml souboru."""
        config_path = os.path.join(os.path.dirname(__file__), 'config.yaml')
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
                logger.info(f"✅ Načtena konfigurace z {config_path}")
                return config
        except Exception as e:
            logger.warning(f"⚠️ Nelze načíst config.yaml: {e}, používám výchozí konfiguraci")
            return {
                'llm_system_message': '''Jsi asistent pro dohledávky v datovém skladu (DWH). 
                Vždy odpověz v Markdownu, v jazyce dotazu, stručně a přesně.'''
            }
    
    async def initialize(self) -> bool:
        """Initialize the orchestrator and all tools."""
        try:
            logger.info("🚀 Initializing DWH Assistant Orchestrator...")
            
            # Initialize AI clients
            if not self.ai_config.api_key:
                logger.error("❌ Missing OPENAI_API_KEY")
                return False
            
            self.ai_client = AsyncOpenAI(
                api_key=self.ai_config.api_key,
                base_url=self.ai_config.base_url
            )
            
            self.embedding_client = AsyncOpenAI(
                api_key=self.embedding_config.api_key,
                base_url=self.embedding_config.base_url
            )
            
            # Initialize tool manager with embedding client
            self.tool_manager = ToolManager(embedding_client=self.embedding_client)
            success = await self.tool_manager.initialize()
            
            if not success:
                logger.error("❌ Failed to initialize tool manager")
                return False
            
            # Register for cleanup
            await self.exit_stack.enter_async_context(self.tool_manager)
            
            self._initialized = True
            logger.info("✅ DWH Assistant Orchestrator initialized successfully")
            logger.info(f"📊 Available tools: {', '.join(self.tool_manager.get_available_tools())}")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to initialize orchestrator: {e}")
            return False
    
    async def shutdown(self) -> None:
        """Cleanup and shutdown."""
        try:
            await self.exit_stack.aclose()
            logger.info("✅ Orchestrator shutdown complete")
        except Exception as e:
            logger.error(f"❌ Error during shutdown: {e}")
    
    async def process_query(self, request: QueryRequest) -> Dict[str, Any]:
        """
        Process user query through the tool system.
        
        Args:
            request: Query request with user query and options
            
        Returns:
            Structured response with results
        """
        if not self._initialized:
            return {
                "success": False,
                "error": "Orchestrator not initialized",
                "query": request.query
            }
        
        try:
            logger.info(f"🔍 Processing query: '{request.query}'")
            
            # Step 1: Analyze query and select tools
            # Podle nové strategie: VŽDY začni s Qdrant toolem
            if request.preferred_tools:
                # Use specified tools
                selected_tools = [(tool, 1.0) for tool in request.preferred_tools 
                                if tool in self.tool_manager.get_available_tools()]
            else:
                # Nová strategie: VŽDY začni s Qdrant, další nástroje později
                available_tools = self.tool_manager.get_available_tools()
                if "qdrant_tool" in available_tools:
                    # Primárně Qdrant s vysokou důvěryhodností
                    selected_tools = [("qdrant_tool", 1.0)]
                    logger.info(f"🎯 Automatic tool selection: Starting with Qdrant (primary strategy)")
                else:
                    # Fallback: původní logika pro případy bez Qdrant
                    selected_tools = await self.tool_manager.analyze_query_and_select_tools(
                        request.query, 
                        request.context
                    )
            
            if not selected_tools:
                return {
                    "success": False,
                    "error": "No suitable tools found for this query",
                    "query": request.query,
                    "available_tools": self.tool_manager.get_available_tools()
                }
            
            # Step 2: Execute with primary tool (Qdrant)
            tool_name, confidence = selected_tools[0]
            logger.info(f"🎯 Using tool: {tool_name} (confidence: {confidence:.2f})")
            
            # Execute primary tool operation
            # Příprava kontextu s collection_name pokud je zadán
            tool_context = dict(request.context) if request.context else {}
            if request.collection_name:
                tool_context["collection_name"] = request.collection_name
                logger.info(f"📁 Using custom collection: {request.collection_name}")
            
            result = await self.tool_manager.execute_with_best_tool(
                query=request.query,
                context=tool_context
            )
            
            # TODO: Budoucí implementace - analýza výsledků z Qdrant a rozhodnutí o dalších nástrojích
            # if result.get("success") and self._needs_additional_tools(result):
            #     additional_results = await self._execute_additional_tools(result, request.query)
            #     result = self._merge_tool_results(result, additional_results)
            
            # Step 3: Compose intelligent response using AI agent
            # Agent má v system message instrukce pro orchestraci dalších nástrojů
            if result.get("success", False):
                enhanced_response = await self._compose_response(
                    request.query,
                    result,
                    request.include_raw_data
                )
                return enhanced_response
            else:
                return {
                    "success": False,
                    "error": result.get("error", "Tool execution failed"),
                    "query": request.query,
                    "tool_result": result if request.include_raw_data else None
                }
                
        except Exception as e:
            logger.error(f"❌ Error processing query: {e}")
            return {
                "success": False,
                "error": str(e),
                "query": request.query
            }
    
    async def _compose_response(self, query: str, tool_result: Dict[str, Any], include_raw_data: bool) -> Dict[str, Any]:
        """
        Compose intelligent response using AI agent.
        
        Args:
            query: Original user query
            tool_result: Result from tool execution
            include_raw_data: Whether to include raw data in response
            
        Returns:
            Enhanced response with AI-composed answer
        """
        try:
            # Extract relevant data from tool result
            search_results = tool_result.get("result", {})
            
            # Check if it's a search result with content
            if isinstance(search_results, dict) and "content" in search_results:
                content = search_results.get("content", [])
                if content and len(content) > 0:
                    # Parse the JSON content
                    text_content = content[0].get("text", "")
                    if text_content:
                        try:
                            # Parse the JSON response from Qdrant
                            parsed_data = json.loads(text_content)
                            results_data = parsed_data.get("results", [])
                            
                            if results_data and len(results_data) > 0:
                                # Format results for AI processing
                                formatted_results = []
                                for hit in results_data[:5]:  # Limit to top 5 results
                                    payload = hit.get("payload", {})
                                    score = hit.get("score", 0.0)
                                    
                                    formatted_results.append({
                                        "relevance_score": score,
                                        "document": payload.get("file_name", "Unknown"),
                                        "content": payload.get("text", "")[:500],  # Limit content length
                                        "metadata": {
                                            "type": payload.get("type", "Unknown"),
                                            "section": payload.get("section_index", "N/A")
                                        },
                                        "links": payload.get("links", []),
                                        "image_links": payload.get("image_links", [])
                                    })
                                
                                # Použij system message z konfigurace
                                system_message = self.config.get('llm_system_message', '')
                                
                                # Připrav kontext pro AI agenta
                                search_context = json.dumps(formatted_results, indent=2, ensure_ascii=False)
                                
                                # Vytvoř zprávy pro AI agenta podle standardu
                                messages = [
                                    {
                                        "role": "system", 
                                        "content": system_message.replace("{{QUERY}}", query)
                                    },
                                    {
                                        "role": "user",
                                        "content": f"Dotaz: {query}\n\nVýsledky vyhledávání:\n{search_context}"
                                    }
                                ]
                                
                                # Get AI response
                                ai_response = await self.ai_client.chat.completions.create(
                                    model=self.ai_config.model_name,
                                    messages=messages,
                                    max_tokens=self.ai_config.max_tokens,
                                    temperature=self.ai_config.temperature
                                )
                                
                                ai_answer = ai_response.choices[0].message.content
                                
                                # Compose final response
                                response = {
                                    "success": True,
                                    "query": query,
                                    "answer": ai_answer,
                                    "tool_used": tool_result.get("tool_used", "unknown"),
                                    "confidence": tool_result.get("confidence", 0.0),
                                    "results_found": len(results_data),
                                    "search_metadata": {
                                        "collection": parsed_data.get("collection", "unknown"),
                                        "search_type": parsed_data.get("search_type", "unknown")
                                    }
                                }
                                
                                if include_raw_data:
                                    response["raw_data"] = {
                                        "tool_result": tool_result,
                                        "formatted_results": formatted_results,
                                        "system_message": system_message,
                                        "messages": messages
                                    }
                                
                                return response
                        
                        except json.JSONDecodeError:
                            # If we can't parse as JSON, treat as direct text response
                            logger.warning("⚠️ Could not parse tool result as JSON, using direct response")
            
            # Fallback: Non-search result or unparseable content
            return {
                "success": True,
                "query": query,
                "result": tool_result.get("result", "No specific result"),
                "tool_used": tool_result.get("tool_used", "unknown"),
                "raw_data": tool_result if include_raw_data else None
            }
                
        except Exception as e:
            logger.error(f"❌ Error composing response: {e}")
            return {
                "success": False,
                "error": f"Failed to compose response: {str(e)}",
                "query": query,
                "tool_result": tool_result if include_raw_data else None
            }
    
    async def get_tool_status(self) -> Dict[str, Any]:
        """Get status of all tools."""
        if not self._initialized or not self.tool_manager:
            return {
                "initialized": False,
                "tools": {}
            }
        
        tools_info = self.tool_manager.get_all_tools_info()
        
        # Get capabilities for each tool
        for tool_name in tools_info:
            try:
                capabilities = await self.tool_manager.get_server_capabilities(tool_name)
                tools_info[tool_name]["capabilities"] = capabilities
            except Exception as e:
                tools_info[tool_name]["capabilities"] = {"error": str(e)}
        
        return {
            "initialized": True,
            "tools": tools_info
        }


# Global orchestrator instance
orchestrator = DWHAssistantOrchestrator()

# FastAPI app
app = FastAPI(
    title="DWH Assistant - Clean Architecture",
    description="Simplified DWH Assistant using proper MCP client tools",
    version="2.0.0"
)


# Startup and shutdown events
@app.on_event("startup")
async def startup_event():
    """Initialize orchestrator on startup."""
    success = await orchestrator.initialize()
    if not success:
        logger.error("❌ Failed to initialize orchestrator")
        raise RuntimeError("Orchestrator initialization failed")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown."""
    await orchestrator.shutdown()


# API Endpoints
@app.get("/")
async def root():
    """Root endpoint with service information."""
    return {
        "service": "DWH Assistant - Clean Architecture",
        "version": "2.0.0",
        "status": "running",
        "architecture": "Orchestrator -> Tool Manager -> MCP Tools -> MCP Servers",
        "endpoints": {
            "query": "POST /query - Main query processing",
            "status": "GET /status - Orchestrator and tool status",
            "tools": "GET /tools - Available tools information",
            "servers": "GET /servers - Backward compatibility (maps to tools)",
            "health": "GET /health - Health check",
            "root": "GET / - This information"
        },
        "note": "This is the refactored version with clean architecture. /servers endpoint provided for backward compatibility."
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    try:
        if orchestrator._initialized:
            return {
                "status": "healthy",
                "service": "dwh-assistant-orchestrator",
                "version": "2.0.0"
            }
        else:
            return {
                "status": "initializing",
                "service": "dwh-assistant-orchestrator"
            }
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Service unhealthy: {str(e)}")


@app.post("/query")
async def process_query(request: QueryRequest):
    """Main query processing endpoint."""
    try:
        result = await orchestrator.process_query(request)
        return JSONResponse(content=result)
    except Exception as e:
        logger.error(f"❌ Error in query endpoint: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/status")
async def get_status():
    """Get orchestrator and tool status."""
    try:
        status = await orchestrator.get_tool_status()
        return JSONResponse(content=status)
    except Exception as e:
        logger.error(f"❌ Error getting status: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/tools")
async def get_tools():
    """Get available tools information."""
    try:
        if not orchestrator._initialized:
            return {"error": "Orchestrator not initialized"}
        
        tools_info = orchestrator.tool_manager.get_all_tools_info()
        return JSONResponse(content=tools_info)
    except Exception as e:
        logger.error(f"❌ Error getting tools info: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/servers")
async def get_servers():
    """
    Compatibility endpoint for backward compatibility with original gateway.
    Maps tools to servers format.
    """
    try:
        if not orchestrator._initialized:
            return {"error": "Orchestrator not initialized"}
        
        # Convert tools info to servers format for backward compatibility
        tools_info = orchestrator.tool_manager.get_all_tools_info()
        
        servers_format = {}
        for tool_name, tool_info in tools_info.items():
            servers_format[tool_name] = {
                "name": tool_info["description"],
                "status": "connected",  # Tools are auto-initialized
                "capabilities": tool_info.get("capabilities", {}),
                "server_url": tool_info["server_url"],
                "operations": tool_info["operations"]
            }
        
        return JSONResponse(content={
            "servers": servers_format,
            "total": len(servers_format),
            "note": "This endpoint is for backward compatibility. Use /tools for detailed info."
        })
    except Exception as e:
        logger.error(f"❌ Error getting servers info: {e}")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    # Get configuration from environment
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8080"))
    debug = os.getenv("DEBUG_MODE", "false").lower() == "true"
    
    logger.info(f"🚀 Starting DWH Assistant Orchestrator on {host}:{port}")
    
    # Run the server
    uvicorn.run(
        "gateway:app",
        host=host,
        port=port,
        reload=debug,
        log_level="info" if not debug else "debug"
    )
