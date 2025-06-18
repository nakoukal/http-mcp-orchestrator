#!/usr/bin/env python3
"""
Test moderního Streamable HTTP transportu
==========================================

Testuje oficiální Streamable HTTP protokol podle MCP 2024-11-05 specifikace.
Tento transport je doporučený (SSE je deprecated).

Použití:
    python test_streamable_http.py

Testuje:
- HTTP endpoint discovery
- MCP protocol initialization přes Streamable HTTP
- Tools listing a volání
- Real-time SSE odpovědi
"""

import asyncio
import json
import aiohttp
import logging

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

async def test_streamable_http_mcp():
    """Test nového Streamable HTTP transportu"""
    server_url = "http://localhost:8083"
    
    logger.info(f"🧪 Testuju Streamable HTTP transport na {server_url}")
    
    async with aiohttp.ClientSession() as session:
        # Podle MCP dokumentace - Streamable HTTP používá POST na hlavní endpoint
        endpoints_to_try = ["/", "/mcp", "/messages"]
        
        for endpoint in endpoints_to_try:
            logger.info(f"🔍 Zkouším endpoint: {endpoint}")
            
            # Initialize request podle MCP specifikace
            init_request = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {
                        "roots": {"listChanged": False},
                        "sampling": {}
                    },
                    "clientInfo": {
                        "name": "streamable-http-test",
                        "version": "1.0.0"
                    }
                }
            }
            
            try:
                async with session.post(
                    f"{server_url}{endpoint}",
                    json=init_request,
                    headers={
                        "Content-Type": "application/json",
                        "Accept": "application/json, text/event-stream"
                    }
                ) as response:
                    logger.info(f"📡 Endpoint {endpoint} response: {response.status}")
                    
                    if response.status in [200, 202]:
                        # Check if we got session ID in headers
                        session_id = response.headers.get('Mcp-Session-Id')
                        if session_id:
                            logger.info(f"✅ Získán session ID: {session_id}")
                        
                        content_type = response.headers.get('content-type', '')
                        
                        if 'application/json' in content_type:
                            result = await response.json()
                            logger.info(f"✅ JSON response: {json.dumps(result, indent=2)}")
                            
                            if result.get('result') and 'capabilities' in result['result']:
                                logger.info("🎯 Úspěšná inicializace! Pokračujem s testy...")
                                await test_tools_with_session(session, server_url, endpoint, session_id)
                                return True
                                
                        elif 'text/event-stream' in content_type:
                            logger.info("📡 Server odpověděl SSE streamem")
                            # Read and parse SSE events
                            count = 0
                            init_result = None
                            async for line in response.content:
                                line_str = line.decode('utf-8').strip()
                                if line_str:
                                    logger.info(f"SSE event: {line_str}")
                                    
                                    # Parse SSE data lines
                                    if line_str.startswith('data: '):
                                        try:
                                            data_json = json.loads(line_str[6:])  # Remove 'data: ' prefix
                                            if data_json.get('result') and 'capabilities' in data_json['result']:
                                                logger.info("🎯 Úspěšná inicializace přes SSE! Pokračujem s testy...")
                                                init_result = data_json
                                                break
                                        except json.JSONDecodeError:
                                            pass
                                    
                                    count += 1
                                    if count > 10:  # Read more events to find the result
                                        break
                            
                            if init_result:
                                await test_tools_with_session(session, server_url, endpoint, session_id)
                                return True
                        else:
                            text_result = await response.text()
                            logger.info(f"✅ Text response: {text_result}")
                            
                    elif response.status == 404:
                        logger.info(f"❌ Endpoint {endpoint} nenalezen")
                    else:
                        logger.info(f"❌ Endpoint {endpoint} error: {response.status}")
                        
            except Exception as e:
                logger.error(f"❌ Chyba při testu {endpoint}: {e}")
                
        logger.error("❌ Žádný endpoint nefunguje pro Streamable HTTP")
        return False

async def test_tools_with_session(session, base_url, endpoint, session_id=None):
    """Test tools s session ID - každý request je samostatný POST podle MCP Streamable HTTP"""
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream"  # Server vyžaduje oba content types
    }
    if session_id:
        headers["Mcp-Session-Id"] = session_id
    
    # Tools list request - nový samostatný POST request
    tools_request = {
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/list",
        "params": {}  # Přidáváme prázdný params objekt podle MCP spec
    }
    
    logger.info("📤 Posílám tools/list request jako nový POST...")
    async with session.post(
        f"{base_url}{endpoint}",
        json=tools_request,
        headers=headers
    ) as response:
        logger.info(f"🔄 Tools list status: {response.status}")
        
        if response.status in [200, 202]:
            content_type = response.headers.get('content-type', '')
            
            if 'application/json' in content_type:
                result = await response.json()
                logger.info(f"✅ Tools JSON: {json.dumps(result, indent=2)}")
                
                # Test list_collections specifically
                if 'result' in result and 'tools' in result['result']:
                    tools = result['result']['tools']
                    list_collections_tool = next((t for t in tools if t['name'] == 'list_collections'), None)
                    
                    if list_collections_tool:
                        logger.info("🎯 Testuju list_collections tool...")
                        await test_list_collections(session, base_url, endpoint, session_id)
                        
            elif 'text/event-stream' in content_type:
                logger.info("📡 Tools list přes SSE stream...")
                async for line in response.content:
                    line_str = line.decode('utf-8').strip()
                    if line_str and line_str.startswith('data: '):
                        try:
                            data_json = json.loads(line_str[6:])
                            logger.info(f"✅ Tools SSE: {json.dumps(data_json, indent=2)}")
                            
                            if 'result' in data_json and 'tools' in data_json['result']:
                                tools = data_json['result']['tools']
                                list_collections_tool = next((t for t in tools if t['name'] == 'list_collections'), None)
                                
                                if list_collections_tool:
                                    logger.info("🎯 Testuju list_collections tool...")
                                    await test_list_collections(session, base_url, endpoint, session_id)
                                break
                        except json.JSONDecodeError:
                            pass
        else:
            logger.error(f"❌ Tools list failed: {response.status}")
            error_text = await response.text()
            logger.error(f"Error details: {error_text}")

async def test_list_collections(session, base_url, endpoint, session_id=None):
    """Test list_collections tool - nový samostatný POST request"""
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream"  # Server vyžaduje oba content types
    }
    if session_id:
        headers["Mcp-Session-Id"] = session_id
    
    tool_request = {
        "jsonrpc": "2.0",
        "id": 3,
        "method": "tools/call",
        "params": {
            "name": "list_collections",
            "arguments": {}
        }
    }
    
    logger.info("📤 Posílám list_collections tool call jako nový POST...")
    async with session.post(
        f"{base_url}{endpoint}",
        json=tool_request,
        headers=headers
    ) as response:
        logger.info(f"🔄 List collections status: {response.status}")
        
        if response.status in [200, 202]:
            content_type = response.headers.get('content-type', '')
            
            if 'application/json' in content_type:
                result = await response.json()
                logger.info(f"✅ Collections JSON result: {json.dumps(result, indent=2)}")
                
            elif 'text/event-stream' in content_type:
                logger.info("📡 Collections přes SSE stream...")
                async for line in response.content:
                    line_str = line.decode('utf-8').strip()
                    if line_str and line_str.startswith('data: '):
                        try:
                            data_json = json.loads(line_str[6:])
                            logger.info(f"✅ Collections SSE result: {json.dumps(data_json, indent=2)}")
                            break
                        except json.JSONDecodeError:
                            pass
            else:
                text_result = await response.text()
                logger.info(f"✅ Collections text result: {text_result}")
        else:
            logger.error(f"❌ List collections failed: {response.status}")
            error_text = await response.text()
            logger.error(f"Error details: {error_text}")

if __name__ == "__main__":
    asyncio.run(test_streamable_http_mcp())
