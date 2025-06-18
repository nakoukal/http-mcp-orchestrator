# tools/qdrant_tools.py
"""
Qdrant tool for MCP orchestrator
Communicates with external Qdrant MCP server on localhost:8083 using MCP protocol
"""

import logging
import json
import aiohttp
import os
from typing import List, Dict, Any
from pydantic import Field
from dotenv import load_dotenv
# Import server for tool registration
from servers.qdrant_server import server

# Load .env file
load_dotenv()

logger = logging.getLogger(__name__)

# MCP Qdrant server configuration
QDRANT_MCP_URL = os.getenv('QDRANT_MCP_URL', 'http://localhost:8083/mcp/')  # Full URL with endpoint
QDRANT_COLLECTION_NAME = os.getenv('QDRANT_COLLECTION_NAME', 'dwh')  # Default collection name from .env
EMBEDDING_MODEL = os.getenv('EMBEDDING_MODEL', 'cohere.embed-multilingual-v3')
EMBEDDING_API_URL = os.getenv('OPENAI_BASE_URL', 'https://ai-gateway.vitesco.io/v1')
EMBEDDING_API_KEY = os.getenv('OPENAI_API_KEY')

debug_mode = os.getenv('DEBUG_MODE', 'false').lower() == 'true'

# Debug output of configuration
if debug_mode:
    logger.debug(f"🔧 QDRANT_MCP_URL: {QDRANT_MCP_URL}")
    logger.debug(f"🔧 QDRANT_COLLECTION_NAME: {QDRANT_COLLECTION_NAME}")
    logger.debug(f"🔧 EMBEDDING_MODEL: {EMBEDDING_MODEL}")
    logger.debug(f"🔧 DEBUG_MODE: {debug_mode}")

async def _call_qdrant_mcp_tool(tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
    """
    Calls tool on external Qdrant MCP server using MCP protocol.
    Implements proper MCP workflow: initialize → initialized → tools/call
    
    Args:
        tool_name: Tool name (e.g. 'search_vectors', 'list_collections')
        arguments: Arguments for the tool
    
    Returns:
        Result from MCP server
    """
    logger.debug(f"📤 Calling MCP tool '{tool_name}' on {QDRANT_MCP_URL}")
    logger.debug(f"📋 Arguments: {json.dumps(arguments, indent=2)}")
    
    async with aiohttp.ClientSession() as session:
        try:
            # STEP 1: Initialize MCP session
            init_request = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}},
                    "clientInfo": {"name": "qdrant-orchestrator", "version": "1.0.0"}
                }
            }
            
            headers = {
                "Content-Type": "application/json",
                "Accept": "application/json, text/event-stream"
            }
            
            # Initialize request
            async with session.post(
                QDRANT_MCP_URL,
                json=init_request,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=30)
            ) as response:
                
                if response.status != 200:
                    error_text = await response.text()
                    logger.error(f"❌ Initialize failed {response.status}: {error_text}")
                    raise Exception(f"MCP initialize failed: {response.status}")
                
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
                QDRANT_MCP_URL,
                json=notif_request,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=30)
            ) as response:
                if response.status != 200:
                    logger.warning(f"⚠️ Initialized notification failed: {response.status}")
            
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
                QDRANT_MCP_URL,
                json=tool_request,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=30)
            ) as response:
                
                if response.status == 200:
                    # Parse SSE response line by line with timeout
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
                                        raise Exception(f"Tool error: {error_text}")
                                    result_found = True
                                    return result['result']
                                elif 'error' in result:
                                    logger.error(f"❌ MCP error: {result['error']}")
                                    raise Exception(f"MCP server error: {result['error']}")
                                else:
                                    logger.warning(f"⚠️ Unexpected MCP response: {result}")
                                    result_found = True
                                    return result
                            except json.JSONDecodeError as e:
                                logger.debug(f"Skipping non-JSON SSE line: {line_str}")
                                continue
                        elif line_str == '' and result_found:
                            # Empty line after result - end of SSE stream
                            break
                    
                    if not result_found:
                        raise Exception("No valid response received from MCP server")
                        
                else:
                    error_text = await response.text()
                    logger.error(f"❌ Tool call HTTP error {response.status}: {error_text}")
                    raise Exception(f"Tool call HTTP error {response.status}: {error_text}")
                    
        except aiohttp.ClientError as e:
            logger.error(f"❌ Connection error to MCP server: {e}")
            raise Exception(f"Cannot connect to Qdrant MCP server at {QDRANT_MCP_URL}: {e}")

async def _generate_embedding(text: str, deps) -> List[float]:
    """
    Generates embedding for text using embedding API.
    
    Args:
        text: Text for embedding
        deps: Dependencies with OpenAI client
    
    Returns:
        Embedding vector
    """
    try:
        logger.debug(f"🔄 Generating embedding for text: '{text[:100]}...'")
        
        embedding_response = await deps.openai.embeddings.create(
            input=text,
            model=deps.embedding_model_name,
        )
        
        assert len(embedding_response.data) == 1, (
            f'Expected 1 embedding, received {len(embedding_response.data)}'
        )
        
        embedding = embedding_response.data[0].embedding
        logger.debug(f"✅ Embedding generated, dimensions: {len(embedding)}")
        
        return embedding
        
    except Exception as e:
        logger.error(f"❌ Error generating embeddings: {e}")
        raise Exception(f"Failed to generate embedding: {e}")

async def _perform_qdrant_search(
    deps,
    search_query: str,
    collection_name: str,
    top_k: int
) -> str:
    """
    Performs search in Qdrant using external MCP server.
    
    1. Generates embedding for query
    2. Calls search_vectors tool on MCP server
    3. Formats results for LLM
    """
    logger.info(f"🔍 Searching in collection '{collection_name}' query: '{search_query}' (top_k={top_k})")
    
    try:
        # 1. Generate embedding for query
        query_embedding = await _generate_embedding(search_query, deps)
        
        # 2. Call search_vectors on MCP server
        search_arguments = {
            "collection_name": collection_name,
            "query_vector": query_embedding,
            "limit": top_k,
            "score_threshold": 0.3  # Optimized value
        }
        
        mcp_result = await _call_qdrant_mcp_tool("search_vectors", search_arguments)
        
        # 3. Process results from MCP server
        if not mcp_result or 'results' not in mcp_result:
            logger.warning(f"⚠️ Empty result from MCP server: {mcp_result}")
            return "No relevant documentation found."
            
        search_results = mcp_result['results']
        total_found = mcp_result.get('total_found', len(search_results))
        
        logger.info(f"✅ Found {total_found} results from MCP Qdrant server")
        
        if not search_results:
            return "No relevant documentation found."
            
        # 4. Format results for LLM (same as before)
        formatted_results_for_llm = []
        for hit in search_results:
            payload = hit.get('payload', {})
            score = hit.get('score', 0.0)
            
            if debug_mode:
                logger.debug(f"Point payload from Qdrant: {json.dumps(payload, indent=2, ensure_ascii=False)}")

            source_type = payload.get('type', 'Unknown')
            file_name = payload.get('file_name', 'Unknown document')
            page = str(payload.get('section_index', 'Not available'))
            text_content = payload.get('text', '')
            links = payload.get('links', [])
            image_links = payload.get('image_links', [])

            formatted_links = [
                f"[{link.get('text', 'Source link')}]({link['url']})"
                for link in links
                if isinstance(link, dict) and link.get('url')
            ]
            links_section = "\n### Links:\n" + ("\n".join(formatted_links) if formatted_links else "No links available.")

            formatted_images = [
                f"![{img.get('alt_text', 'Image')}]({img['url']})"
                for img in image_links
                if isinstance(img, dict) and img.get('url')
            ]
            images_section = "\n### Images:\n" + ("\n".join(formatted_images) if formatted_images else "No images available.")

            source_info_lines = [
                "--- Source Document ---",
                f"Source Type: {source_type}",
                f"PDF Name: {file_name}",
                f"Page: {page}",
                f"Relevance Score: {score:.3f}",
                "--- Content ---",
                text_content,
                links_section,
                images_section,
                "---"
            ]
            
            if debug_mode:
                logger.debug(f"Formatted output for LLM: {source_info_lines}")
            
            formatted_results_for_llm.append("\n".join(source_info_lines))

        return '\n\n'.join(formatted_results_for_llm)
        
    except Exception as e:
        logger.error(f"❌ Error searching via MCP: {e}")
        return f"Error searching database: {str(e)}"


@server.tool()
async def search_qdrant_collection(
    search_query: str = Field(..., description="Query to search in the collection."),
    collection_name: str = Field(default_factory=lambda: QDRANT_COLLECTION_NAME, description=f"Name of collection to search in. Default: {os.getenv('QDRANT_COLLECTION_NAME', 'dwh')}"),
    top_k: int = Field(4, description="Number of most similar documents to find.")
) -> str:
    """
    Search for relevant documents in specified Qdrant collection using external MCP server. 
    Uses collection name from QDRANT_COLLECTION_NAME environment variable by default.
    Use this tool for queries related to stored documents.
    Example: 'What are the definitions for sales?', 'Where can I find customer report?', 'How is churn rate calculated?'
    """
    # Get context using server.get_context()
    context = server.get_context()
    deps = context.request_context.lifespan_context
    
    return await _perform_qdrant_search(deps, search_query, collection_name, top_k)