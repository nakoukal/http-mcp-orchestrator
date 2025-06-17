#!/usr/bin/env python3
"""
Clean Qdrant MCP Server following MCP standard
===============================================

This server provides only Qdrant-specific functionalities as MCP primitives:
- Tools: for vector search and operations
- Resources: for accessing data in collections
- Prompts: for search query templates

Without PydanticAI agent - that's now in the orchestrator!
"""

from __future__ import annotations
import os
import sys
import signal
import logging
from typing import List, Optional, Any, Dict
from dataclasses import dataclass
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

# MCP Server components  
from mcp.server.fastmcp import FastMCP
import httpx
from qdrant_client import AsyncQdrantClient
from dotenv import load_dotenv

# === CONFIGURATION ===
load_dotenv()

qdrant_url = os.getenv('QDRANT_URL')
qdrant_api_key = os.getenv('QDRANT_API_KEY')
debug_mode = os.getenv('DEBUG_MODE', 'false').lower() == 'true'

logging.basicConfig(
    level=logging.DEBUG if debug_mode else logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stderr)],
)
logger = logging.getLogger(__name__)

if not qdrant_url:
    logger.error("Missing QDRANT_URL in .env file")
    sys.exit(1)

# === LIFESPAN CONTEXT ===
@dataclass
class QdrantContext:
    """Context for Qdrant MCP server"""
    qdrant_client: AsyncQdrantClient

@asynccontextmanager
async def qdrant_lifespan(server: FastMCP) -> AsyncIterator[QdrantContext]:
    """Qdrant server lifecycle management"""
    logger.info("Initializing Qdrant MCP server...")
    
    # Connect to Qdrant
    qdrant_client = AsyncQdrantClient(
        url=qdrant_url, 
        api_key=qdrant_api_key, 
        prefer_grpc=False
    )
    
    try:
        # Test connection
        await qdrant_client.get_collections()
        logger.info("Qdrant connection successful")
        
        context = QdrantContext(qdrant_client=qdrant_client)
        yield context
        
    except Exception as e:
        logger.error(f"Error connecting to Qdrant: {e}")
        raise
    finally:
        logger.info("Closing Qdrant client...")
        await qdrant_client.close()

# Initialize MCP server
server = FastMCP(name='QdrantMCPServer', lifespan=qdrant_lifespan)

# === MCP TOOLS ===

@server.tool()
async def search_vectors(
    collection_name: str,
    query_vector: List[float],
    limit: int = 10,
    score_threshold: Optional[float] = None,
    filters: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Search for vectors in Qdrant collection by similarity.
    
    Args:
        collection_name: Name of the collection in Qdrant
        query_vector: Vector for search (embeddings)
        limit: Maximum number of results (default: 10)
        score_threshold: Minimum score for filtering (optional)
        filters: Additional filters for search (optional)
    
    Returns:
        Dictionary with search results
    """
    ctx = server.get_context()
    qdrant_client = ctx.request_context.lifespan_context.qdrant_client
    
    try:
        # Build filter (if specified)
        qdrant_filter = None
        if filters:
            from qdrant_client.models import Filter, FieldCondition, Range, MatchValue
            # Simple filter implementation - can be extended
            filter_conditions = []
            for key, value in filters.items():
                if isinstance(value, str):
                    filter_conditions.append(
                        FieldCondition(key=key, match=MatchValue(value=value))
                    )
                elif isinstance(value, (int, float)):
                    filter_conditions.append(
                        FieldCondition(key=key, range=Range(gte=value, lte=value))
                    )
            
            if filter_conditions:
                qdrant_filter = Filter(must=filter_conditions)
        
        # Search
        search_result = await qdrant_client.search(
            collection_name=collection_name,
            query_vector=query_vector,
            limit=limit,
            score_threshold=score_threshold,
            query_filter=qdrant_filter,
            with_payload=True,
            with_vectors=False
        )
        
        # Format results
        results = []
        for point in search_result:
            results.append({
                "id": str(point.id),
                "score": float(point.score),
                "payload": point.payload or {}
            })
        
        return {
            "collection": collection_name,
            "query_info": {
                "limit": limit,
                "score_threshold": score_threshold,
                "filters_applied": filters is not None
            },
            "results": results,
            "total_found": len(results)
        }
        
    except Exception as e:
        logger.error(f"Error searching in collection {collection_name}: {e}")
        raise Exception(f"Search failed: {str(e)}")

@server.tool()
async def search_text(
    collection_name: str, 
    query_text: str, 
    limit: int = 5,
    score_threshold: float = 0.7
) -> Dict[str, Any]:
    """
    Search for similar vectors based on text query (requires embedding model).
    NOTE: This is a placeholder - in production the orchestrator should generate embeddings.
    
    Args:
        collection_name: Name of Qdrant collection
        query_text: Text query for search
        limit: Maximum number of results 
        score_threshold: Minimum similarity score
        
    Returns:
        Dictionary with search results or error
    """
    logger.info(f"Text search query in collection '{collection_name}': '{query_text}'")
    
    # This tool is a placeholder - the orchestrator should:
    # 1. Convert query_text to embedding using embedding model
    # 2. Call search_vectors with the resulting vector
    
    return {
        "error": "Text search requires orchestrator with embedding model. Use search_vectors with appropriate embedding vector.",
        "collection": collection_name,
        "query": query_text,
        "suggestion": "Orchestrator should convert text to embedding and call search_vectors tool."
    }

@server.tool() 
async def list_collections() -> Dict[str, Any]:
    """
    Returns a list of all available Qdrant collections.
    
    Returns:
        Dictionary with list of collections and their metadata
    """
    logger.info("Getting list of Qdrant collections")
    
    ctx = server.get_context()
    qdrant_client = ctx.request_context.lifespan_context.qdrant_client
    
    try:
        collections_response = await qdrant_client.get_collections()
        
        collections_info = []
        for collection in collections_response.collections:
            # CollectionDescription only has 'name' attribute
            # For additional info, need to call get_collection() for each collection
            collection_data = {"name": collection.name}
            
            # Try to get basic collection information
            try:
                collection_detail = await qdrant_client.get_collection(collection.name)
                collection_data.update({
                    "vectors_count": collection_detail.vectors_count or 0,
                    "indexed_vectors_count": collection_detail.indexed_vectors_count or 0,
                    "points_count": collection_detail.points_count or 0
                })
            except Exception as detail_error:
                logger.warning(f"Failed to get details for collection {collection.name}: {detail_error}")
                collection_data.update({
                    "vectors_count": "unknown",
                    "indexed_vectors_count": "unknown",
                    "points_count": "unknown"
                })
            
            collections_info.append(collection_data)
        
        return {
            "collections": collections_info,
            "total_collections": len(collections_info)
        }
        
    except Exception as e:
        logger.error(f"Error getting collections: {e}")
        raise Exception(f"Getting collections failed: {str(e)}")

@server.tool()
async def get_collection_info(collection_name: str) -> Dict[str, Any]:
    """
    Get detailed information about a specific Qdrant collection.
    
    Args:
        collection_name: Name of the collection
        
    Returns:
        Detailed collection information
    """
    logger.info(f"Getting information about collection '{collection_name}'")
    
    ctx = server.get_context() 
    qdrant_client = ctx.request_context.lifespan_context.qdrant_client
    
    try:
        collection_info = await qdrant_client.get_collection(collection_name)
        
        # Get some points for structure analysis
        try:
            sample_points = await qdrant_client.scroll(
                collection_name=collection_name,
                limit=3,
                with_payload=True,
                with_vectors=False
            )
            
            # Analyze payload structure
            payload_keys = set()
            if sample_points[0]:  # If there are any points
                for point in sample_points[0]:
                    if point.payload:
                        payload_keys.update(point.payload.keys())
        except Exception as e:
            logger.warning(f"Failed to get sample points: {e}")
            sample_points = ([], None)
            payload_keys = set()
        
        # Basic collection information
        result = {
            "name": collection_name,
            "vectors_count": collection_info.vectors_count or 0,
            "indexed_vectors_count": collection_info.indexed_vectors_count or 0, 
            "points_count": collection_info.points_count or 0,
        }
        
        # Status (if exists)
        if hasattr(collection_info, 'status') and collection_info.status:
            result["status"] = str(collection_info.status)
        
        # Configuration (simplified)
        if hasattr(collection_info, 'config') and collection_info.config:
            result["config"] = {
                "available": True
            }
            
        # Payload schema
        result["payload_schema"] = {
            "detected_fields": list(payload_keys),
            "sample_count": len(sample_points[0]) if sample_points[0] else 0
        }
        
        return result
        
    except Exception as e:
        logger.error(f"Error getting collection info: {e}")
        raise Exception(f"Getting collection information failed: {str(e)}")

# === MCP RESOURCES ===

@server.resource("qdrant://collections")
async def collections_resource() -> str:
    """
    Resource providing list of all collections as text data.
    """
    logger.info("Providing resource: collections list")
    
    ctx = server.get_context()
    qdrant_client = ctx.request_context.lifespan_context.qdrant_client
    
    try:
        collections = await qdrant_client.get_collections()
        
        result = "Available Qdrant collections:\n\n"
        for collection in collections.collections:
            result += f"- {collection.name}\n"
            
        if not collections.collections:
            result += "No collections found.\n"
            
        return result
        
    except Exception as e:
        return f"Error getting collections: {e}"

@server.resource("qdrant://collection/{collection_name}")
async def collection_resource(collection_name: str) -> str:
    """
    Resource providing details about a specific collection.
    
    Args:
        collection_name: Name of the collection
    """
    logger.info(f"Providing resource: collection details '{collection_name}'")
    
    ctx = server.get_context()
    qdrant_client = ctx.request_context.lifespan_context.qdrant_client
    
    try:
        collection_info = await qdrant_client.get_collection(collection_name)
        
        result = f"Information about collection '{collection_name}':\n\n"
        result += f"- Vector count: {collection_info.vectors_count}\n"
        result += f"- Status: {collection_info.status.value if collection_info.status else 'unknown'}\n"
        
        if collection_info.config.params:
            result += f"- Vector size: {collection_info.config.params.size}\n"
            if collection_info.config.params.distance:
                result += f"- Distance metric: {collection_info.config.params.distance.value}\n"
                
        return result
        
    except Exception as e:
        return f"Error getting information about collection '{collection_name}': {e}"

# === MCP PROMPTS ===

@server.prompt()
def vector_search_prompt(
    collection_name: str,
    search_query: str,
    limit: int = 10
) -> str:
    """
    Prompt for efficient searching in Qdrant collection.
    
    Args:
        collection_name: Name of collection for search
        search_query: User's text query  
        limit: Number of results
    """
    return f"""You are helping with vector search in Qdrant collection '{collection_name}'.

User query: "{search_query}"
Search limit: {limit}

To perform this search, you need to:
1. First convert the user query to embeddings using an embedding model
2. Use the search_vectors tool with the collection name and embeddings
3. Analyze the results and provide a helpful summary

Available tools:
- search_vectors: Search for similar vectors in the collection using embeddings
- search_text: Placeholder tool (requires orchestrator with embedding model)
- get_collection_info: Get detailed information about the collection structure
- list_collections: List all available collections

Please help the user find relevant information from the vector database."""

@server.prompt()
def collection_analysis_prompt(collection_name: str) -> str:
    """
    Prompt for analyzing Qdrant collection structure and content.
    
    Args:
        collection_name: Name of collection to analyze
    """
    return f"""You are helping analyze the Qdrant collection '{collection_name}'.

Your task is to:
1. Get detailed information about the collection using get_collection_info tool
2. Analyze the collection structure, size, and configuration
3. Examine the payload schema and available fields
4. Provide insights about the data organization and potential search strategies

Please provide a comprehensive analysis of this collection including:
- Basic statistics (vector count, size, etc.)
- Data structure and schema
- Recommendations for search and filtering
- Any potential issues or optimizations

Use the available tools:
- get_collection_info: Get detailed collection information
- list_collections: See this collection in context of all collections"""

@server.prompt()
def qdrant_help_prompt() -> str:
    """
    General help prompt for working with Qdrant MCP server.
    """
    return """You are helping users work with Qdrant vector database through MCP (Model Context Protocol).

Available capabilities:

TOOLS:
- search_vectors: Search for similar vectors using embedding vectors
- search_text: Placeholder for text search (requires orchestrator)
- list_collections: Get all available collections
- get_collection_info: Get detailed info about a specific collection

RESOURCES:
- qdrant://collections: Access to collections list
- qdrant://collection/{name}: Access to specific collection info

PROMPTS:
- vector_search_prompt: Helps with vector search tasks
- collection_analysis_prompt: Helps with collection analysis
- qdrant_help_prompt: This help prompt

Common workflows:
1. List collections to see what's available
2. Get collection info to understand structure
3. Search vectors using embeddings (generated by orchestrator)
4. Analyze results and provide insights

This is a pure MCP server - AI agent logic is handled by the orchestrator.
Please ask what you'd like to do with the Qdrant database!"""

# === MAIN EXECUTION ===

if __name__ == '__main__':
    logger.info("Starting clean Qdrant MCP server...")
    
    # Signal handling for proper shutdown
    def handle_signal(sig, frame):
        logger.info(f"Received signal {sig}. Shutting down server...")
        sys.exit(0)
    
    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)
    
    try:
        server.run()  # Start MCP server via stdio
    except Exception as e:
        logger.error(f"Error starting server: {e}")
        sys.exit(1)
    finally:
        logger.info("Qdrant MCP server terminated")
