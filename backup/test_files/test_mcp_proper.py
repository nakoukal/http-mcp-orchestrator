#!/usr/bin/env python3
"""
Test správného MCP workflow
===========================

1. Initialize → získat session ID
2. tools/list se session ID
3. tools/call se session ID
"""

import asyncio
import json
import aiohttp
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_proper_mcp_workflow():
    """Test správného MCP workflow s session managementem"""
    server_url = "http://localhost:8083/mcp"
    
    async with aiohttp.ClientSession() as session:
        # KROK 1: Initialize a získat session ID
        logger.info("🔧 KROK 1: Initialize MCP session...")
        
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
                    "name": "qdrant-orchestrator",
                    "version": "1.0.0"
                }
            }
        }
        
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream"
        }
        
        session_id = None
        async with session.post(server_url, json=init_request, headers=headers) as response:
            logger.info(f"Initialize status: {response.status}")
            
            if response.status == 200:
                # Získat session ID z headers
                session_id = response.headers.get('Mcp-Session-Id')
                logger.info(f"✅ Session ID: {session_id}")
                
                # Parse initialize response
                async for line in response.content:
                    line_str = line.decode('utf-8').strip()
                    if line_str and line_str.startswith('data: '):
                        data = json.loads(line_str[6:])
                        logger.info(f"✅ Initialize result: {json.dumps(data['result'], indent=2)}")
                        break
            else:
                logger.error(f"❌ Initialize failed: {response.status}")
                return
        
        if not session_id:
            logger.error("❌ Žádný session ID nebyl získán!")
            return
        
        # KROK 2: tools/list se session ID
        logger.info("\n🔧 KROK 2: tools/list se session ID...")
        
        tools_headers = headers.copy()
        tools_headers["Mcp-Session-Id"] = session_id
        
        tools_request = {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/list"
            # Úplně vynecháme params
        }
        
        async with session.post(server_url, json=tools_request, headers=tools_headers) as response:
            logger.info(f"Tools list status: {response.status}")
            
            if response.status == 200:
                content_type = response.headers.get('content-type', '')
                
                if 'text/event-stream' in content_type:
                    # Parse SSE response
                    async for line in response.content:
                        line_str = line.decode('utf-8').strip()
                        if line_str and line_str.startswith('data: '):
                            data = json.loads(line_str[6:])
                            
                            if 'result' in data and 'tools' in data['result']:
                                logger.info(f"✅ Dostupné tools: {len(data['result']['tools'])}")
                                for tool in data['result']['tools']:
                                    logger.info(f"  - {tool['name']}: {tool.get('description', 'No description')}")
                                
                                # KROK 3: Test konkrétního tool
                                await test_tool_call(session, server_url, session_id, data['result']['tools'])
                                return
                            elif 'error' in data:
                                logger.error(f"❌ Tools list error: {data['error']}")
                                return
                            break
                else:
                    result = await response.json()
                    logger.info(f"✅ Tools JSON: {json.dumps(result, indent=2)}")
            else:
                error_text = await response.text()
                logger.error(f"❌ Tools list failed: {error_text}")

async def test_tool_call(session, server_url, session_id, available_tools):
    """Test volání konkrétního tool"""
    logger.info("\n🔧 KROK 3: Test tool call...")
    
    # Najít tool, který můžeme testovat
    test_tool = None
    for tool in available_tools:
        if tool['name'] in ['list_collections', 'search_vectors']:
            test_tool = tool
            break
    
    if not test_tool:
        logger.warning("❌ Žádný testovatelný tool nebyl nalezen")
        return
    
    logger.info(f"🎯 Testuju tool: {test_tool['name']}")
    
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "Mcp-Session-Id": session_id
    }
    
    # Sestavit tool call podle tool spec
    tool_request = {
        "jsonrpc": "2.0",
        "id": 3,
        "method": "tools/call",
        "params": {
            "name": test_tool['name'],
            "arguments": {}  # Prázdné argumenty pro list_collections
        }
    }
    
    async with session.post(server_url, json=tool_request, headers=headers) as response:
        logger.info(f"Tool call status: {response.status}")
        
        if response.status == 200:
            content_type = response.headers.get('content-type', '')
            
            if 'text/event-stream' in content_type:
                # Parse SSE response
                async for line in response.content:
                    line_str = line.decode('utf-8').strip()
                    if line_str and line_str.startswith('data: '):
                        data = json.loads(line_str[6:])
                        
                        if 'result' in data:
                            logger.info(f"✅ Tool result: {json.dumps(data['result'], indent=2)}")
                        elif 'error' in data:
                            logger.error(f"❌ Tool error: {data['error']}")
                        break
            else:
                result = await response.json()
                logger.info(f"✅ Tool JSON: {json.dumps(result, indent=2)}")
        else:
            error_text = await response.text()
            logger.error(f"❌ Tool call failed: {error_text}")

if __name__ == "__main__":
    asyncio.run(test_proper_mcp_workflow())
