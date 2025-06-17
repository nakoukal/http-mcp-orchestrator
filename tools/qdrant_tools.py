# tools/qdrant_tools.py
"""
Qdrant tool pro MCP orchestrátor
Komunikuje s externím Qdrant MCP serverem na localhost:8083 pomocí MCP protokolu
"""

import logging
import json
import aiohttp
import os
from typing import List, Dict, Any
from pydantic import Field
from dotenv import load_dotenv
# Importujeme server pro registraci toolů
from servers.qdrant_server import server

# Načtení .env souboru
load_dotenv()

logger = logging.getLogger(__name__)

# Konfigurace MCP Qdrant serveru
QDRANT_MCP_URL = os.getenv('QDRANT_MCP_URL', 'http://localhost:8083/mcp/')  # Plná URL s endpointem
EMBEDDING_MODEL = os.getenv('EMBEDDING_MODEL', 'cohere.embed-multilingual-v3')
EMBEDDING_API_URL = os.getenv('OPENAI_BASE_URL', 'https://ai-gateway.vitesco.io/v1')
EMBEDDING_API_KEY = os.getenv('OPENAI_API_KEY')

debug_mode = os.getenv('DEBUG_MODE', 'false').lower() == 'true'

# Debug výstup konfigurace
if debug_mode:
    logger.debug(f"🔧 QDRANT_MCP_URL: {QDRANT_MCP_URL}")
    logger.debug(f"🔧 EMBEDDING_MODEL: {EMBEDDING_MODEL}")
    logger.debug(f"🔧 DEBUG_MODE: {debug_mode}")

async def _call_qdrant_mcp_tool(tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
    """
    Volá tool na externím Qdrant MCP serveru pomocí MCP protokolu.
    Implementuje správný MCP workflow: initialize → initialized → tools/call
    
    Args:
        tool_name: Název toolu (např. 'search_vectors', 'list_collections')
        arguments: Argumenty pro tool
    
    Returns:
        Výsledek z MCP serveru
    """
    logger.debug(f"📤 Volám MCP tool '{tool_name}' na {QDRANT_MCP_URL}")
    logger.debug(f"📋 Argumenty: {json.dumps(arguments, indent=2)}")
    
    async with aiohttp.ClientSession() as session:
        try:
            # KROK 1: Initialize MCP session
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
                
                # Získat session ID z headers
                session_id = response.headers.get('Mcp-Session-Id')
                if not session_id:
                    logger.warning("⚠️ Žádný session ID v response")
                else:
                    logger.debug(f"✅ Session ID: {session_id}")
                    headers["Mcp-Session-Id"] = session_id
                
                # Parse SSE response pro initialize result
                content = await response.read()
                for line in content.decode('utf-8').split('\n'):
                    if line.startswith('data: '):
                        init_result = json.loads(line[6:])
                        logger.debug(f"✅ Initialize result: {init_result}")
                        break
            
            # KROK 2: Send initialized notification
            notif_request = {"jsonrpc": "2.0", "method": "notifications/initialized"}
            async with session.post(
                QDRANT_MCP_URL,
                json=notif_request,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=30)
            ) as response:
                if response.status != 200:
                    logger.warning(f"⚠️ Initialized notification failed: {response.status}")
            
            # KROK 3: Call actual tool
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
                    # Parse SSE response
                    content = await response.read()
                    for line in content.decode('utf-8').split('\n'):
                        if line.startswith('data: '):
                            result = json.loads(line[6:])
                            logger.debug(f"✅ Tool response: {json.dumps(result, indent=2)}")
                            
                            if 'result' in result:
                                # Zkontroluj, zda není error v result struktuře
                                if result['result'].get('isError', False):
                                    error_text = result['result']['content'][0]['text']
                                    logger.error(f"❌ Tool error: {error_text}")
                                    raise Exception(f"Tool error: {error_text}")
                                return result['result']
                            elif 'error' in result:
                                logger.error(f"❌ MCP error: {result['error']}")
                                raise Exception(f"MCP server error: {result['error']}")
                            else:
                                logger.warning(f"⚠️ Neočekávaná MCP odpověď: {result}")
                                return result
                            break
                        
                else:
                    error_text = await response.text()
                    logger.error(f"❌ Tool call HTTP error {response.status}: {error_text}")
                    raise Exception(f"Tool call HTTP error {response.status}: {error_text}")
                    
        except aiohttp.ClientError as e:
            logger.error(f"❌ Connection error to MCP server: {e}")
            raise Exception(f"Cannot connect to Qdrant MCP server at {QDRANT_MCP_URL}: {e}")

async def _generate_embedding(text: str, deps) -> List[float]:
    """
    Generuje embedding pro text pomocí embedding API.
    
    Args:
        text: Text pro embedding
        deps: Dependencies s OpenAI klientem
    
    Returns:
        Embedding vektor
    """
    try:
        logger.debug(f"🔄 Generuji embedding pro text: '{text[:100]}...'")
        
        embedding_response = await deps.openai.embeddings.create(
            input=text,
            model=deps.embedding_model_name,
        )
        
        assert len(embedding_response.data) == 1, (
            f'Očekával se 1 embedding, obdrženo {len(embedding_response.data)}'
        )
        
        embedding = embedding_response.data[0].embedding
        logger.debug(f"✅ Embedding vygenerován, dimenze: {len(embedding)}")
        
        return embedding
        
    except Exception as e:
        logger.error(f"❌ Chyba při generování embeddings: {e}")
        raise Exception(f"Nepodařilo se vygenerovat embedding: {e}")

async def _perform_qdrant_search(
    deps,
    search_query: str,
    collection_name: str,
    top_k: int
) -> str:
    """
    Provede vyhledávání v Qdrant pomocí externího MCP serveru.
    
    1. Vygeneruje embedding pro dotaz
    2. Zavolá search_vectors tool na MCP serveru
    3. Zformátuje výsledky pro LLM
    """
    logger.info(f"🔍 Vyhledávám v kolekci '{collection_name}' dotaz: '{search_query}' (top_k={top_k})")
    
    try:
        # 1. Vygeneruj embedding pro dotaz
        query_embedding = await _generate_embedding(search_query, deps)
        
        # 2. Zavolej search_vectors na MCP serveru
        search_arguments = {
            "collection_name": collection_name,
            "query_vector": query_embedding,
            "limit": top_k,
            "score_threshold": 0.3  # Optimalizovaná hodnota
        }
        
        mcp_result = await _call_qdrant_mcp_tool("search_vectors", search_arguments)
        
        # 3. Zpracuj výsledky z MCP serveru
        if not mcp_result or 'results' not in mcp_result:
            logger.warning(f"⚠️ Prázdný výsledek z MCP serveru: {mcp_result}")
            return "Nenalezena žádná relevantní dokumentace."
            
        search_results = mcp_result['results']
        total_found = mcp_result.get('total_found', len(search_results))
        
        logger.info(f"✅ Nalezeno {total_found} výsledků z MCP Qdrant serveru")
        
        if not search_results:
            return "Nenalezena žádná relevantní dokumentace."
            
        # 4. Zformátuj výsledky pro LLM (stejně jako předtím)
        formatted_results_for_llm = []
        for hit in search_results:
            payload = hit.get('payload', {})
            score = hit.get('score', 0.0)
            
            if debug_mode:
                logger.debug(f"Payload bodu z Qdrantu: {json.dumps(payload, indent=2, ensure_ascii=False)}")

            source_type = payload.get('type', 'Neznámé')
            file_name = payload.get('file_name', 'Neznámý dokument')
            page = str(payload.get('section_index', 'Není k dispozici'))
            text_content = payload.get('text', '')
            links = payload.get('links', [])
            image_links = payload.get('image_links', [])

            formatted_links = [
                f"[{link.get('text', 'Odkaz na zdroj')}]({link['url']})"
                for link in links
                if isinstance(link, dict) and link.get('url')
            ]
            links_section = "\n### Odkazy:\n" + ("\n".join(formatted_links) if formatted_links else "Žádné odkazy nejsou k dispozici.")

            formatted_images = [
                f"![{img.get('alt_text', 'Obrázek')}]({img['url']})"
                for img in image_links
                if isinstance(img, dict) and img.get('url')
            ]
            images_section = "\n### Obrázky:\n" + ("\n".join(formatted_images) if formatted_images else "Žádné obrázky nejsou k dispozici.")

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
                logger.debug(f"Formátovaný výstup pro LLM: {source_info_lines}")
            
            formatted_results_for_llm.append("\n".join(source_info_lines))

        return '\n\n'.join(formatted_results_for_llm)
        
    except Exception as e:
        logger.error(f"❌ Chyba při vyhledávání přes MCP: {e}")
        return f"Chyba při vyhledávání v databázi: {str(e)}"


@server.tool()
async def search_qdrant_collection(
    search_query: str = Field(..., description="Dotaz k vyhledání v kolekci."),
    collection_name: str = Field("dwh", description="Název kolekce, ve které se má vyhledávat (např. 'dwh', 'imt', 'docs')."),
    top_k: int = Field(4, description="Počet nejpodobnějších dokumentů k vyhledání.")
) -> str:
    """
    Vyhledá relevantní dokumenty v zadané Qdrant kolekci pomocí externího MCP serveru. 
    Použijte tento nástroj pro dotazy týkající se uložených dokumentů.
    Příklad: 'Jaké jsou definice pro prodeje?', 'Kde najdu report o zákaznících?', 'Jak se počítá churn rate?'
    """
    # Získáme kontext pomocí server.get_context()
    context = server.get_context()
    deps = context.request_context.lifespan_context
    
    return await _perform_qdrant_search(deps, search_query, collection_name, top_k)