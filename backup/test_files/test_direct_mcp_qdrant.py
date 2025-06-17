#!/usr/bin/env python3
"""
Direct Test MCP Qdrant Tool
============================

Přímý test nového qdrant_tools.py, který testuje MCP komunikaci
s externím Qdrant serverem na localhost:8083.
"""

import asyncio
import logging
import sys
import os

# Přidáme path pro import
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.qdrant_tools import _call_qdrant_mcp_tool, _generate_embedding
from tools.qdrant_tools import QDRANT_MCP_URL, debug_mode

logging.basicConfig(level=logging.DEBUG if debug_mode else logging.INFO)
logger = logging.getLogger(__name__)

async def test_mcp_connection():
    """Test základního MCP připojení"""
    logger.info(f"🔗 Testuju MCP připojení na {QDRANT_MCP_URL}")
    
    try:
        # Test list_collections tool
        result = await _call_qdrant_mcp_tool("list_collections", {})
        logger.info(f"✅ list_collections result: {result}")
        
        if 'collections' in result:
            collections = result['collections']
            logger.info(f"📋 Nalezeno {len(collections)} kolekcí")
            for col in collections:
                logger.info(f"   - {col.get('name', 'unknown')}")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ MCP test failed: {e}")
        return False

async def test_search_vectors():
    """Test search_vectors toolu s dummy embeddings"""
    logger.info("🔍 Testuju search_vectors s dummy embeddings...")
    
    try:
        # Dummy embedding vektor (1024 dimenze pro Cohere)
        dummy_embedding = [0.1] * 1024
        
        search_args = {
            "collection_name": "dwh",
            "query_vector": dummy_embedding,
            "limit": 3,
            "score_threshold": 0.3
        }
        
        result = await _call_qdrant_mcp_tool("search_vectors", search_args)
        logger.info(f"✅ search_vectors result: {result}")
        
        if 'results' in result:
            results = result['results']
            logger.info(f"🎯 Nalezeno {len(results)} výsledků")
            for i, hit in enumerate(results):
                score = hit.get('score', 0.0)
                logger.info(f"   {i+1}. Score: {score:.3f}")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ search_vectors test failed: {e}")
        return False

async def main():
    """Hlavní test funkce"""
    logger.info("🧪 Spouštím direct test MCP Qdrant Tool")
    logger.info("=====================================")
    
    # Test 1: MCP připojení
    success1 = await test_mcp_connection()
    
    # Test 2: Search vectors
    success2 = await test_search_vectors()
    
    if success1 and success2:
        logger.info("✅ Všechny testy prošly!")
        return 0
    else:
        logger.error("❌ Některé testy selhaly!")
        return 1

if __name__ == "__main__":
    exit_code = asyncio.run(main())
