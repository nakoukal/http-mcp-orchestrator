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
- MCP Servers - External containerized servers (qdrant-mcp-server, etc.)
"""

import asyncio
import json
import logging
import os
import yaml  # Přidáno pro načítání config.yaml
from contextlib import AsyncExitStack, asynccontextmanager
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
    provider: str  # 'openai', 'ollama', 'anthropic'
    model_name: str
    base_url: str
    api_key: Optional[str] = None
    embedding_model_key: Optional[str] = None  # Specific key for embedding model
    embedding_base_url: Optional[str] = None  # Specific base URL for embedding model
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
    """Main orchestrator for DWH Assistant."""
    
    def __init__(self, config: AIAgentConfig):
        self.config = config
        
        # Initialize AI client based on provider
        if config.provider.lower() == 'openai':
            from openai import AsyncOpenAI
            self.client = AsyncOpenAI(
                api_key=config.api_key,
                base_url=config.base_url
            )
            # Use separate embedding configuration if provided
            embedding_key = config.embedding_model_key or config.api_key
            embedding_url = config.embedding_base_url or config.base_url
            self.embedding_client = AsyncOpenAI(
                api_key=embedding_key,
                base_url=embedding_url
            )
        elif config.provider.lower() == 'ollama':
            from openai import AsyncOpenAI
            # Ollama uses OpenAI-compatible API
            self.client = AsyncOpenAI(
                api_key=config.api_key or "ollama",  # Ollama doesn't require real API key
                base_url=config.base_url
            )
            # For embeddings, use separate configuration if provided
            if config.embedding_model_key or config.embedding_base_url:
                embedding_key = config.embedding_model_key or config.api_key or "ollama"
                embedding_url = config.embedding_base_url or config.base_url
                self.embedding_client = AsyncOpenAI(
                    api_key=embedding_key,
                    base_url=embedding_url
                )
            else:
                self.embedding_client = self.client
        else:
            raise ValueError(f"Unsupported AI provider: {config.provider}")
        
        # Initialize tool manager with embedding client
        self.tool_manager = ToolManager(embedding_client=self.embedding_client)
        self.exit_stack = AsyncExitStack()
        
        # Load YAML configuration for system messages etc.
        self.yaml_config = self._load_config()
        
        self.initialized = False
    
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
            
            # Validate configuration based on provider
            if self.config.provider == 'openai' and not self.config.api_key:
                logger.error("❌ Missing OPENAI_API_KEY for OpenAI provider")
                return False
            
            # Initialize tool manager with embedding client
            await self.tool_manager.initialize()
            
            # Register for cleanup
            await self.exit_stack.enter_async_context(self.tool_manager)
            
            self.initialized = True
            logger.info("✅ DWH Assistant Orchestrator initialized successfully")
            logger.info(f"🤖 Using LLM provider: {self.config.provider}")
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
        if not self.initialized:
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
            logger.info(f"🤖 Composing response for query: {query}")
            logger.info(f"🔍 Tool result structure: {json.dumps(tool_result, indent=2, ensure_ascii=False)[:1000]}")
            
            # Extract relevant data from tool result
            search_results = tool_result.get("result", {})
            
            # Check if it's a search result with content
            logger.info(f"🔍 Search results type: {type(search_results)}, has content: {'content' in search_results if isinstance(search_results, dict) else False}")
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
                                system_message = self.yaml_config.get('llm_system_message', '')
                                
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
                                
                                # Get AI response with error handling
                                try:
                                    ai_response = await self.client.chat.completions.create(
                                        model=self.config.model_name,
                                        messages=messages,
                                        max_tokens=self.config.max_tokens,
                                        temperature=self.config.temperature
                                    )
                                    ai_answer = ai_response.choices[0].message.content
                                    logger.info(f"🔍 AI Response content: '{ai_answer}' (length: {len(ai_answer) if ai_answer else 0})")
                                except Exception as ai_error:
                                    logger.error(f"❌ AI model error: {ai_error}")
                                    # Fallback to simple search results summary
                                    collection_name = parsed_data.get("collection", "unknown")
                                    ai_answer = f"""## Nalezené informace k dotazu: {query}

Nalezeno {len(formatted_results)} relevantních výsledků z kolekce '{collection_name}':

""" + "\n\n".join([
                                        f"**{i+1}. {result['file_name']} (strana {result['page_num']})**\n{result['text']}"
                                        for i, result in enumerate(formatted_results[:3])
                                    ])
                                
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
                                
                                logger.info(f"✅ Returning AI response with answer length: {len(ai_answer)}")
                                return response
                        
                        except json.JSONDecodeError as json_error:
                            # If we can't parse as JSON, treat as direct text response
                            logger.warning(f"⚠️ Could not parse tool result as JSON: {json_error}")
                            logger.warning(f"⚠️ Failed to parse content: {text_content[:200]}...")
            
            # Fallback: Non-search result or unparseable content
            logger.warning("⚠️ Using fallback response - no answer field will be generated")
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
        if not self.initialized or not self.tool_manager:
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


def create_ai_config() -> AIAgentConfig:
    """Create AI configuration from environment variables."""
    provider = os.getenv("LLM_PROVIDER", "openai").lower()
    
    if provider == "openai":
        return AIAgentConfig(
            provider=provider,
            model_name=os.getenv("OPENAI_MODEL") or os.getenv("OPENAI_MODEL_NAME", "gpt-4"),
            base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
            api_key=os.getenv("OPENAI_API_KEY"),
            embedding_model_key=os.getenv("EMBEDDING_MODEL_KEY") or None,
            embedding_base_url=os.getenv("EMBEDDING_BASE_URL") or None,
            max_tokens=int(os.getenv("MAX_TOKENS", "2000")),
            temperature=float(os.getenv("TEMPERATURE", "0.7"))
        )
    elif provider == "ollama":
        return AIAgentConfig(
            provider=provider,
            model_name=os.getenv("OLLAMA_MODEL", "llama2"),
            base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1"),
            api_key=os.getenv("OLLAMA_API_KEY"),  # Optional for Ollama
            embedding_model_key=os.getenv("EMBEDDING_MODEL_KEY") or None,
            embedding_base_url=os.getenv("EMBEDDING_BASE_URL") or None,
            max_tokens=int(os.getenv("MAX_TOKENS", "2000")),
            temperature=float(os.getenv("TEMPERATURE", "0.7"))
        )
    else:
        raise ValueError(f"Unsupported LLM provider: {provider}")


# Global orchestrator instance
config = create_ai_config()
orchestrator = DWHAssistantOrchestrator(config)

# Base URL configuration for subfolder deployment (nginx proxy)
BASE_URL_PREFIX = os.getenv('BASE_URL_PREFIX', '/dwh-assistant').rstrip('/')

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    # Startup
    logger.info("🚀 Starting DWH Assistant application...")
    success = await orchestrator.initialize()
    if not success:
        logger.error("❌ Failed to initialize orchestrator")
        raise RuntimeError("Orchestrator initialization failed")
    
    yield
    
    # Shutdown
    logger.info("🔄 Shutting down DWH Assistant application...")
    await orchestrator.shutdown()

# FastAPI app with base URL support and modern lifespan
app = FastAPI(
    title="DWH Assistant - Clean Architecture",
    description="Simplified DWH Assistant using proper MCP client tools",
    version="2.0.0",
    docs_url=f"{BASE_URL_PREFIX}/docs" if BASE_URL_PREFIX else "/docs",
    redoc_url=f"{BASE_URL_PREFIX}/redoc" if BASE_URL_PREFIX else "/redoc",
    openapi_url=f"{BASE_URL_PREFIX}/openapi.json" if BASE_URL_PREFIX else "/openapi.json",
    lifespan=lifespan
)


# Helper function for API routes with base URL support
def api_route(path: str) -> str:
    """Generate API route path with base URL prefix."""
    return f"{BASE_URL_PREFIX}{path}" if BASE_URL_PREFIX else path


# API Endpoints
@app.get(api_route("/"))
async def read_root():
    """Root endpoint with basic info."""
    return {
        "message": "DWH Assistant - Clean Architecture",
        "version": "2.0.0",
        "status": "running",
        "base_url": BASE_URL_PREFIX or "/",
        "documentation": f"{BASE_URL_PREFIX}/docs" if BASE_URL_PREFIX else "/docs",
        "endpoints": {
            "health": f"{BASE_URL_PREFIX}/health" if BASE_URL_PREFIX else "/health",
            "query": f"{BASE_URL_PREFIX}/query" if BASE_URL_PREFIX else "/query",
            "status": f"{BASE_URL_PREFIX}/status" if BASE_URL_PREFIX else "/status",
            "tools": f"{BASE_URL_PREFIX}/tools" if BASE_URL_PREFIX else "/tools",
            "servers": f"{BASE_URL_PREFIX}/servers" if BASE_URL_PREFIX else "/servers"
        }
    }


# Docker health check endpoint (without BASE_URL_PREFIX for compatibility)
@app.get("/health")
async def docker_health_check():
    """Docker health check endpoint - always available without prefix."""
    try:
        if not orchestrator.tool_manager:
            return JSONResponse(
                status_code=503,
                content={"status": "unhealthy", "error": "Orchestrator not initialized"}
            )
        
        return {
            "status": "healthy",
            "timestamp": __import__('datetime').datetime.now().isoformat(),
            "base_url": BASE_URL_PREFIX or "/",
            "note": f"Full health endpoint: {BASE_URL_PREFIX}/health" if BASE_URL_PREFIX else "Full health endpoint: /health"
        }
    except Exception as e:
        logger.error(f"Docker health check failed: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "unhealthy", "error": str(e)}
        )


@app.get(api_route("/health"))
async def health_check():
    """Health check endpoint."""
    try:
        # Check if orchestrator is initialized
        if not orchestrator.tool_manager:
            return JSONResponse(
                status_code=503,
                content={"status": "unhealthy", "error": "Orchestrator not initialized"}
            )
        
        # Get tool statuses
        tool_statuses = orchestrator.tool_manager.get_all_tools_info()
        
        return {
            "status": "healthy",
            "timestamp": __import__('datetime').datetime.now().isoformat(),
            "tools": tool_statuses
        }
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "unhealthy", "error": str(e)}
        )


@app.post(api_route("/query"))
async def process_query(request: QueryRequest):
    """Main query processing endpoint."""
    try:
        result = await orchestrator.process_query(request)
        return JSONResponse(content=result)
    except Exception as e:
        logger.error(f"❌ Error in query endpoint: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get(api_route("/status"))
async def get_status():
    """Get orchestrator and tool status."""
    try:
        status = await orchestrator.get_tool_status()
        return JSONResponse(content=status)
    except Exception as e:
        logger.error(f"❌ Error getting status: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get(api_route("/tools"))
async def get_tools():
    """Get available tools information."""
    try:
        if not orchestrator.initialized:
            return {"error": "Orchestrator not initialized"}
        
        tools_info = orchestrator.tool_manager.get_all_tools_info()
        return JSONResponse(content=tools_info)
    except Exception as e:
        logger.error(f"❌ Error getting tools info: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get(api_route("/servers"))
async def get_servers():
    """
    Compatibility endpoint for backward compatibility with original gateway.
    Maps tools to servers format.
    """
    try:
        if not orchestrator.initialized:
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
