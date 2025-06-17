"""
Skript pro manuální testování MCP Gateway.
Tento skript umožňuje rychlé testování připojení k MCP serverům a volání jejich nástrojů.
"""
import os
import sys
import asyncio
import logging
import httpx
from typing import Dict, List, Any, Optional

# Přidáme kořenovou složku do PYTHONPATH, abychom mohli importovat moduly projektu
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from gateway import MCP_SERVERS

# Konfigurace logování
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

# URL gateway
GATEWAY_URL = "http://localhost:8084"

async def test_server_connection(server_id: str):
    """Test připojení k MCP serveru."""
    logger.info(f"Testuji připojení k serveru '{server_id}'...")
    
    try:
        session_info = await get_or_create_session(server_id)
        tools = session_info["tools"]
        
        logger.info(f"Připojení k serveru '{server_id}' úspěšné.")
        logger.info(f"Dostupné nástroje ({len(tools)}):")
        
        for i, tool in enumerate(tools, 1):
            logger.info(f"{i}. {tool.name}: {tool.description}")
        
        return session_info
    except Exception as e:
        logger.error(f"Chyba při připojení k serveru '{server_id}': {e}")
        return None

async def test_tool_call(server_id: str, tool_name: str, params: Dict[str, Any]):
    """Test volání nástroje na MCP serveru."""
    logger.info(f"Testuji volání nástroje '{tool_name}' na serveru '{server_id}' s parametry: {params}")
    
    try:
        session_info = await get_or_create_session(server_id)
        session = session_info["session"]
        
        result = await session.call_tool(tool_name, params)
        
        logger.info(f"Volání nástroje '{tool_name}' úspěšné.")
        if hasattr(result, 'content') and result.content:
            content = result.content[0].text if result.content[0].text else "Prázdná odpověď"
            logger.info(f"Odpověď: {content[:500]}..." if len(content) > 500 else f"Odpověď: {content}")
        else:
            logger.info("Nástroj nevrátil žádný obsah.")
        
        return result
    except Exception as e:
        logger.error(f"Chyba při volání nástroje '{tool_name}': {e}")
        return None

async def run_tests():
    """Spuštění testů."""
    # 1. Test připojení k serverům
    for server_id in MCP_SERVERS:
        await test_server_connection(server_id)
        print("\n" + "-" * 80 + "\n")
    
    # 2. Test volání nástrojů
    if "qdrant_server" in MCP_SERVERS:
        query = "Co je to datový sklad?"
        await test_tool_call(
            "qdrant_server", 
            "search_qdrant_collection", 
            {"search_query": query, "collection_name": "dwh", "top_k": 3}
        )
    
    # Zde můžete přidat další testy pro jiné servery a nástroje

if __name__ == "__main__":
    asyncio.run(run_tests())
