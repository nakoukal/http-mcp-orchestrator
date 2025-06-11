#!/usr/bin/env python3
"""
Čistý Qdrant MCP Server podle MCP standardu
===========================================

Tento server poskytuje pouze Qdrant-specifické funkcionality jako MCP primitives:
- Tools: pro vyhledávání a operace s vektory
- Resources: pro přístup k datům v kolekcích
- Prompts: pro template vyhledávacích dotazů

Bez PydanticAI agenta - ten je nyní v orchestrátoru!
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

# MCP Server komponenty  
from mcp.server.fastmcp import FastMCP
import httpx
from qdrant_client import AsyncQdrantClient
from dotenv import load_dotenv

# === KONFIGURACE ===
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
    logger.error("Chybí QDRANT_URL v .env souboru")
    sys.exit(1)

# === LIFESPAN CONTEXT ===
@dataclass
class QdrantContext:
    """Kontext pro Qdrant MCP server"""
    qdrant_client: AsyncQdrantClient

@asynccontextmanager
async def qdrant_lifespan(server: FastMCP) -> AsyncIterator[QdrantContext]:
    """Správa životního cyklu Qdrant serveru"""
    logger.info("Inicializuji Qdrant MCP server...")
    
    # Připojení k Qdrantu
    qdrant_client = AsyncQdrantClient(
        url=qdrant_url, 
        api_key=qdrant_api_key, 
        prefer_grpc=False
    )
    
    try:
        # Test připojení
        await qdrant_client.get_collections()
        logger.info("Připojení k Qdrantu úspěšné")
        
        context = QdrantContext(qdrant_client=qdrant_client)
        yield context
        
    except Exception as e:
        logger.error(f"Chyba při připojování k Qdrantu: {e}")
        raise
    finally:
        logger.info("Ukončuji Qdrant klienta...")
        await qdrant_client.close()

# Inicializace MCP serveru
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
    Vyhledání vektorů v Qdrant kolekci podle podobnosti.
    
    Args:
        collection_name: Název kolekce v Qdrant
        query_vector: Vektor pro vyhledávání (embeddings)
        limit: Maximální počet výsledků (default: 10)
        score_threshold: Minimální score pro filtrování (optional)
        filters: Dodatečné filtry pro vyhledávání (optional)
    
    Returns:
        Dictionary s výsledky vyhledávání
    """
    ctx = server.get_context()
    qdrant_client = ctx.request_context.lifespan_context.qdrant_client
    
    try:
        # Sestavení filtru (pokud je zadán)
        qdrant_filter = None
        if filters:
            from qdrant_client.models import Filter, FieldCondition, Range, MatchValue
            # Jednoduchá implementace filtrů - lze rozšířit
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
        
        # Vyhledávání
        search_result = await qdrant_client.search(
            collection_name=collection_name,
            query_vector=query_vector,
            limit=limit,
            score_threshold=score_threshold,
            query_filter=qdrant_filter,
            with_payload=True,
            with_vectors=False
        )
        
        # Formátování výsledků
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
        logger.error(f"Chyba při vyhledávání v kolekci {collection_name}: {e}")
        raise Exception(f"Vyhledávání selhalo: {str(e)}")

@server.tool()
async def search_text(
    collection_name: str, 
    query_text: str, 
    limit: int = 5,
    score_threshold: float = 0.7
) -> Dict[str, Any]:
    """
    Vyhledává podobné vektory podle textového dotazu (vyžaduje embedding model).
    POZNÁMKA: Toto je placeholder - v produkci by měl orchestrátor generovat embeddings.
    
    Args:
        collection_name: Název Qdrant kolekce
        query_text: Text dotazu pro vyhledávání
        limit: Maximální počet výsledků 
        score_threshold: Minimální skóre podobnosti
        
    Returns:
        Slovník s výsledky vyhledávání nebo chybou
    """
    logger.info(f"Text search dotaz v kolekci '{collection_name}': '{query_text}'")
    
    # Tento tool je placeholder - orchestrátor by měl:
    # 1. Převést query_text na embedding pomocí embedding modelu
    # 2. Zavolat search_vectors s výsledným vektorem
    
    return {
        "error": "Text search vyžaduje orchestrátor s embedding modelem. Použijte search_vectors s příslušným embedding vektorem.",
        "collection": collection_name,
        "query": query_text,
        "suggestion": "Orchestrátor by měl převést text na embedding a zavolat search_vectors tool."
    }

@server.tool() 
async def list_collections() -> Dict[str, Any]:
    """
    Vrátí seznam všech dostupných Qdrant kolekcí.
    
    Returns:
        Slovník se seznamem kolekcí a jejich metadata
    """
    logger.info("Získávám seznam Qdrant kolekcí")
    
    ctx = server.get_context()
    qdrant_client = ctx.request_context.lifespan_context.qdrant_client
    
    try:
        collections_response = await qdrant_client.get_collections()
        
        collections_info = []
        for collection in collections_response.collections:
            # CollectionDescription má pouze atribut 'name'
            # Pro další informace je potřeba volat get_collection() pro každou kolekci
            collection_data = {"name": collection.name}
            
            # Pokusíme se získat základní informace o kolekci
            try:
                collection_detail = await qdrant_client.get_collection(collection.name)
                collection_data.update({
                    "vectors_count": collection_detail.vectors_count or 0,
                    "indexed_vectors_count": collection_detail.indexed_vectors_count or 0,
                    "points_count": collection_detail.points_count or 0
                })
            except Exception as detail_error:
                logger.warning(f"Nepodařilo se získat detaily pro kolekci {collection.name}: {detail_error}")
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
        logger.error(f"Chyba při získávání kolekcí: {e}")
        raise Exception(f"Získání kolekcí selhalo: {str(e)}")

@server.tool()
async def get_collection_info(collection_name: str) -> Dict[str, Any]:
    """
    Získá detailní informace o konkrétní Qdrant kolekci.
    
    Args:
        collection_name: Název kolekce
        
    Returns:
        Detailní informace o kolekci
    """
    logger.info(f"Získávám informace o kolekci '{collection_name}'")
    
    ctx = server.get_context() 
    qdrant_client = ctx.request_context.lifespan_context.qdrant_client
    
    try:
        collection_info = await qdrant_client.get_collection(collection_name)
        
        # Získání některých bodů pro analýzu struktury
        try:
            sample_points = await qdrant_client.scroll(
                collection_name=collection_name,
                limit=3,
                with_payload=True,
                with_vectors=False
            )
            
            # Analýza struktury payload
            payload_keys = set()
            if sample_points[0]:  # Pokud existují nějaké body
                for point in sample_points[0]:
                    if point.payload:
                        payload_keys.update(point.payload.keys())
        except Exception as e:
            logger.warning(f"Nepodařilo se získat ukázkové body: {e}")
            sample_points = ([], None)
            payload_keys = set()
        
        # Základní informace o kolekci
        result = {
            "name": collection_name,
            "vectors_count": collection_info.vectors_count or 0,
            "indexed_vectors_count": collection_info.indexed_vectors_count or 0, 
            "points_count": collection_info.points_count or 0,
        }
        
        # Status (pokud existuje)
        if hasattr(collection_info, 'status') and collection_info.status:
            result["status"] = str(collection_info.status)
        
        # Konfigurace (zjednodušená)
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
        logger.error(f"Chyba při získávání info o kolekci: {e}")
        raise Exception(f"Získání informací o kolekci selhalo: {str(e)}")

# === MCP RESOURCES ===

@server.resource("qdrant://collections")
async def collections_resource() -> str:
    """
    Resource poskytující seznam všech kolekcí jako textová data.
    """
    logger.info("Poskytuju resource: seznam kolekcí")
    
    ctx = server.get_context()
    qdrant_client = ctx.request_context.lifespan_context.qdrant_client
    
    try:
        collections = await qdrant_client.get_collections()
        
        result = "Dostupné Qdrant kolekce:\n\n"
        for collection in collections.collections:
            result += f"- {collection.name}\n"
            
        if not collections.collections:
            result += "Žádné kolekce nenalezeny.\n"
            
        return result
        
    except Exception as e:
        return f"Chyba při získávání kolekcí: {e}"

@server.resource("qdrant://collection/{collection_name}")
async def collection_resource(collection_name: str) -> str:
    """
    Resource poskytující detaily o konkrétní kolekci.
    
    Args:
        collection_name: Název kolekce
    """
    logger.info(f"Poskytuju resource: detaily kolekce '{collection_name}'")
    
    ctx = server.get_context()
    qdrant_client = ctx.request_context.lifespan_context.qdrant_client
    
    try:
        collection_info = await qdrant_client.get_collection(collection_name)
        
        result = f"Informace o kolekci '{collection_name}':\n\n"
        result += f"- Počet vektorů: {collection_info.vectors_count}\n"
        result += f"- Status: {collection_info.status.value if collection_info.status else 'unknown'}\n"
        
        if collection_info.config.params:
            result += f"- Velikost vektoru: {collection_info.config.params.size}\n"
            if collection_info.config.params.distance:
                result += f"- Distance metrika: {collection_info.config.params.distance.value}\n"
                
        return result
        
    except Exception as e:
        return f"Chyba při získávání informací o kolekci '{collection_name}': {e}"

# === MCP PROMPTS ===

@server.prompt()
def vector_search_prompt(
    collection_name: str,
    search_query: str,
    limit: int = 10
) -> str:
    """
    Prompt pro efektivní vyhledávání v Qdrant kolekci.
    
    Args:
        collection_name: Název kolekce pro vyhledávání
        search_query: Textový dotaz uživatele  
        limit: Počet výsledků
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
    Prompt pro analýzu struktury a obsahu Qdrant kolekce.
    
    Args:
        collection_name: Název kolekce k analýze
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
    Obecný help prompt pro práci s Qdrant MCP serverem.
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

# === HLAVNÍ SPUŠTĚNÍ ===

if __name__ == '__main__':
    logger.info("Spouštím čistý Qdrant MCP server...")
    
    # Signal handling pro korektní ukončení
    def handle_signal(sig, frame):
        logger.info(f"Přijat signál {sig}. Ukončuji server...")
        sys.exit(0)
    
    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)
    
    try:
        server.run()  # Spuštění MCP serveru přes stdio
    except Exception as e:
        logger.error(f"Chyba při spuštění serveru: {e}")
        sys.exit(1)
    finally:
        logger.info("Qdrant MCP server ukončen")
