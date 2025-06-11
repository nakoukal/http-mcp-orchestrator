"""
Skript pro manuální testování MCP Gateway přes HTTP API.
Tento skript využívá běžící gateway a komunikuje s ní pomocí HTTP.
"""
import os
import sys
import json
import requests
import logging
import time
from typing import Dict, List, Any, Optional

# Konfigurace logování
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

# URL gateway
GATEWAY_URL = "http://localhost:8084"

def test_server_list():
    """Test získání seznamu serverů."""
    logger.info("Testuji získání seznamu serverů...")
    
    try:
        response = requests.get(f"{GATEWAY_URL}/servers")
        response.raise_for_status()
        
        servers = response.json()
        logger.info(f"Získáno {len(servers)} serverů:")
        
        for i, server in enumerate(servers, 1):
            status = "✅ Online" if server["status"] == "online" else "❌ Offline"
            logger.info(f"{i}. {server['name']} ({server['id']}) - {status}")
            logger.info(f"   Popis: {server['description']}")
            logger.info(f"   Nástroje: {len(server['tools'])}")
        
        return servers
    except Exception as e:
        logger.error(f"Chyba při získávání seznamu serverů: {e}")
        return []

def test_tools_list(server_id: str):
    """Test získání seznamu nástrojů pro server."""
    logger.info(f"Testuji získání seznamu nástrojů pro server '{server_id}'...")
    
    try:
        response = requests.get(f"{GATEWAY_URL}/tools/{server_id}")
        response.raise_for_status()
        
        result = response.json()
        tools = result["tools"]
        
        logger.info(f"Získáno {len(tools)} nástrojů pro server '{server_id}':")
        
        for i, tool in enumerate(tools, 1):
            logger.info(f"{i}. {tool['name']}")
            logger.info(f"   Popis: {tool['description']}")
            logger.info(f"   Parametry: {json.dumps(tool['parameters'], indent=2)}")
        
        return tools
    except Exception as e:
        logger.error(f"Chyba při získávání nástrojů pro server '{server_id}': {e}")
        return []

def test_query(server_id: str, text: str, tool_name: Optional[str] = None, tool_params: Optional[Dict[str, Any]] = None):
    """Test odeslání dotazu na server."""
    logger.info(f"Testuji dotaz na server '{server_id}'...")
    
    try:
        payload = {
            "text": text,
            "server_id": server_id
        }
        
        if tool_name:
            payload["tool_name"] = tool_name
        
        if tool_params:
            payload["tool_params"] = tool_params
        
        logger.info(f"Odesílám dotaz: {json.dumps(payload, indent=2)}")
        
        start_time = time.time()
        response = requests.post(f"{GATEWAY_URL}/query", json=payload)
        response.raise_for_status()
        end_time = time.time()
        
        result = response.json()
        
        logger.info(f"Dotaz zpracován za {end_time - start_time:.2f} sekund.")
        logger.info(f"Použitý nástroj: {result['tool_used']}")
        
        if "result" in result and result["result"]:
            result_text = result["result"]
            logger.info(f"Výsledek: {result_text[:500]}..." if len(result_text) > 500 else f"Výsledek: {result_text}")
        else:
            logger.info("Dotaz nevrátil žádný výsledek.")
        
        return result
    except Exception as e:
        logger.error(f"Chyba při odesílání dotazu: {e}")
        return None

def run_tests():
    """Spuštění všech testů."""
    logger.info("Spouštím testy MCP Gateway API...")
    logger.info("=" * 80)
    
    # Test 1: Získání seznamu serverů
    servers = test_server_list()
    logger.info("-" * 80)
    
    if not servers:
        logger.error("Nelze pokračovat v testech bez seznamu serverů.")
        return
    
    # Test 2: Pro každý online server získáme nástroje
    for server in servers:
        if server["status"] == "online":
            tools = test_tools_list(server["id"])
            logger.info("-" * 80)
            
            # Test 3: Odešleme dotaz na server
            if tools and server["id"] == "qdrant_server":
                test_query(
                    server["id"],
                    "Co je to datový sklad?",
                    "search_qdrant_collection",
                    {"collection_name": "dwh", "top_k": 3}
                )
                logger.info("-" * 80)
                
                # Test 4: Odešleme dotaz bez specifikace nástroje
                test_query(server["id"], "Jak funguje dimenze čas?")
                logger.info("-" * 80)
    
    logger.info("Testy dokončeny.")

if __name__ == "__main__":
    run_tests()
