#!/usr/bin/env python3
"""
Standalone HTTP MCP Server for Qdrant
=====================================

Simplified HTTP MCP server providing Qdrant vector database operations.
No stdio/subprocess dependencies - pure HTTP API for containerized deployment.
"""

import asyncio
import json
import logging
import os
from typing import Any, Dict, List, Optional
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import uvicorn
from contextlib import asynccontextmanager
from qdrant_client import AsyncQdrantClient
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Qdrant configuration
qdrant_url = os.getenv('QDRANT_URL')
qdrant_api_key = os.getenv('QDRANT_API_KEY')

if not qdrant_url:
    logger.error("Missing QDRANT_URL in environment variables")
    raise ValueError("QDRANT_URL is required")

# Global Qdrant client
qdrant_client: Optional[AsyncQdrantClient] = None

# Pydantic models for request/response
class MCPRequest(BaseModel):
    method: str
    params: Dict[str, Any] = {}

class MCPResponse(BaseModel):
    result: Any = None
    error: str = None

class ToolRequest(BaseModel):
    tool_name: str
    arguments: Dict[str, Any] = {}

# FastAPI app with lifespan management
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize and cleanup Qdrant client"""
    global qdrant_client
    
    # Startup - connect to Qdrant
    logger.info("Connecting to Qdrant...")
    qdrant_client = AsyncQdrantClient(
        url=qdrant_url, 
        api_key=qdrant_api_key, 
        prefer_grpc=False
    )
    
    try:
        # Test connection
        await qdrant_client.get_collections()
        logger.info("Qdrant connection successful")
        yield
    except Exception as e:
        logger.error(f"Error connecting to Qdrant: {e}")
        raise
    finally:
        # Shutdown
        logger.info("Closing Qdrant client...")
        if qdrant_client:
            await qdrant_client.close()

app = FastAPI(
    title="Qdrant MCP Server",
    description="HTTP MCP Server for Qdrant Vector Database",
    version="1.0.0",
    lifespan=lifespan
)

# === CORE QDRANT FUNCTIONS ===

async def search_vectors_impl(
    collection_name: str,
    query_vector: List[float],
    limit: int = 10,
    score_threshold: Optional[float] = None,
    filters: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """Search vectors in Qdrant collection"""
    if not qdrant_client:
        raise HTTPException(status_code=503, detail="Qdrant client not initialized")
    
    try:
        search_results = await qdrant_client.search(
            collection_name=collection_name,
            query_vector=query_vector,
            limit=limit,
            score_threshold=score_threshold,
            query_filter=filters
        )
        
        results = []
        for result in search_results:
            results.append({
                "id": result.id,
                "score": result.score,
                "payload": result.payload,
                "vector": result.vector
            })
            
        return {
            "success": True,
            "results": results,
            "count": len(results)
        }
        
    except Exception as e:
        logger.error(f"Error searching vectors: {e}")
        return {"success": False, "error": str(e)}

async def search_text_impl(
    collection_name: str,
    query_text: str,
    limit: int = 10
) -> Dict[str, Any]:
    """Text search in Qdrant collection"""
    if not qdrant_client:
        raise HTTPException(status_code=503, detail="Qdrant client not initialized")
    
    try:
        # Simple payload text search (no embeddings)
        scroll_results = await qdrant_client.scroll(
            collection_name=collection_name,
            limit=limit,
            scroll_filter={
                "must": [
                    {
                        "key": "text",
                        "match": {
                            "text": query_text
                        }
                    }
                ]
            }
        )
        
        results = []
        for result in scroll_results[0]:  # scroll_results is tuple (points, next_page_offset)
            results.append({
                "id": result.id,
                "payload": result.payload,
                "vector": result.vector
            })
            
        return {
            "success": True,
            "results": results,
            "count": len(results)
        }
        
    except Exception as e:
        logger.error(f"Error in text search: {e}")
        return {"success": False, "error": str(e)}

async def list_collections_impl() -> Dict[str, Any]:
    """List all collections in Qdrant"""
    if not qdrant_client:
        raise HTTPException(status_code=503, detail="Qdrant client not initialized")
    
    try:
        collections = await qdrant_client.get_collections()
        collection_names = [col.name for col in collections.collections]
        
        return {
            "success": True,
            "collections": collection_names,
            "count": len(collection_names)
        }
        
    except Exception as e:
        logger.error(f"Error listing collections: {e}")
        return {"success": False, "error": str(e)}

async def get_collection_info_impl(collection_name: str) -> Dict[str, Any]:
    """Get information about specific collection"""
    if not qdrant_client:
        raise HTTPException(status_code=503, detail="Qdrant client not initialized")
    
    try:
        collection_info = await qdrant_client.get_collection(collection_name)
        
        return {
            "success": True,
            "collection_info": {
                "name": collection_info.config.params.vectors.size if hasattr(collection_info.config.params, 'vectors') else None,
                "vector_size": collection_info.config.params.vectors.size if hasattr(collection_info.config.params, 'vectors') else None,
                "points_count": collection_info.points_count,
                "status": collection_info.status
            }
        }
        
    except Exception as e:
        logger.error(f"Error getting collection info: {e}")
        return {"success": False, "error": str(e)}

# === HTTP ENDPOINTS ===

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    try:
        if qdrant_client:
            # Test Qdrant connection
            await qdrant_client.get_collections()
            return {"status": "healthy", "service": "qdrant-mcp-server"}
        return {"status": "starting", "service": "qdrant-mcp-server"}
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(status_code=503, detail=f"Service unhealthy: {str(e)}")

@app.get("/")
async def root():
    """Root endpoint with service information"""
    return {
        "service": "Qdrant MCP Server",
        "version": "1.0.0",
        "status": "running",
        "available_tools": [
            "search_vectors",
            "search_text", 
            "list_collections",
            "get_collection_info"
        ],
        "endpoints": {
            "health": "/health",
            "call_tool": "/mcp/call_tool",
            "collections": "/collections",
            "search": "/search"
        }
    }

@app.post("/mcp/call_tool")
async def call_tool_endpoint(request: Dict[str, Any]):
    """MCP standard tool call endpoint"""
    try:
        method = request.get("method")
        params = request.get("params", {})
        
        if method == "search_vectors":
            result = await search_vectors_impl(**params)
        elif method == "search_text":
            result = await search_text_impl(**params)
        elif method == "list_collections":
            result = await list_collections_impl()
        elif method == "get_collection_info":
            result = await get_collection_info_impl(**params)
        else:
            return {"success": False, "error": f"Unknown method: {method}"}
            
        return result
        
    except Exception as e:
        logger.error(f"Error in call_tool: {e}")
        return {"success": False, "error": str(e)}

# Convenience endpoints for direct access
@app.get("/collections")
async def list_collections_endpoint():
    """List all collections"""
    return await list_collections_impl()

@app.post("/search")
async def search_endpoint(
    collection_name: str,
    query_vector: Optional[List[float]] = None,
    query_text: Optional[str] = None,
    limit: int = 10,
    score_threshold: Optional[float] = None
):
    """Search endpoint (vector or text)"""
    try:
        if query_vector:
            return await search_vectors_impl(
                collection_name=collection_name,
                query_vector=query_vector,
                limit=limit,
                score_threshold=score_threshold
            )
        elif query_text:
            return await search_text_impl(
                collection_name=collection_name,
                query_text=query_text,
                limit=limit
            )
        else:
            return {"success": False, "error": "Either query_vector or query_text is required"}
            
    except Exception as e:
        logger.error(f"Error in search endpoint: {e}")
        return {"success": False, "error": str(e)}

if __name__ == "__main__":
    # Get configuration from environment
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8083"))
    debug = os.getenv("DEBUG_MODE", "false").lower() == "true"
    
    logger.info(f"Starting Qdrant MCP HTTP Server on {host}:{port}")
    
    # Run the server
    uvicorn.run(
        "qdrant_server_http:app",
        host=host,
        port=port,
        reload=debug,
        log_level="info" if not debug else "debug"
    )
