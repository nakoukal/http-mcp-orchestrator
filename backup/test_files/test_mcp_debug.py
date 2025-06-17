#!/usr/bin/env python3
"""
Debug MCP protokolu - testování různých parametrů
================================================

Testuje různé kombinace parametrů pro tools/list a tools/call metody.
"""

import asyncio
import json
import aiohttp
import logging

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

async def test_mcp_methods():
    """Test různých MCP metod s různými parametry"""
    server_url = "http://localhost:8083"
    endpoint = "/mcp"
    
    logger.info(f"🧪 Debug MCP metod na {server_url}{endpoint}")
    
    async with aiohttp.ClientSession() as session:
        # Initialize first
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
                    "name": "mcp-debug",
                    "version": "1.0.0"
                }
            }
        }
        
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream"
        }
        
        # Initialize
        async with session.post(f"{server_url}{endpoint}", json=init_request, headers=headers) as response:
            if response.status == 200:
                session_id = response.headers.get('Mcp-Session-Id')
                logger.info(f"✅ Session ID: {session_id}")
                
                if session_id:
                    headers["Mcp-Session-Id"] = session_id
                
                # Parse SSE response to get capabilities
                async for line in response.content:
                    line_str = line.decode('utf-8').strip()
                    if line_str and line_str.startswith('data: '):
                        try:
                            data = json.loads(line_str[6:])
                            logger.info(f"Init result: {json.dumps(data, indent=2)}")
                            break
                        except json.JSONDecodeError:
                            pass
        
        # Test různých formátů tools/list
        test_cases = [
            {
                "name": "tools/list bez params",
                "request": {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/list"
                }
            },
            {
                "name": "tools/list s prázdnými params",
                "request": {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/list",
                    "params": {}
                }
            },
            {
                "name": "tools/list s null params",
                "request": {
                    "jsonrpc": "2.0",
                    "id": 4,
                    "method": "tools/list",
                    "params": None
                }
            },
            {
                "name": "resources/list",
                "request": {
                    "jsonrpc": "2.0",
                    "id": 5,
                    "method": "resources/list"
                }
            },
            {
                "name": "prompts/list",
                "request": {
                    "jsonrpc": "2.0",
                    "id": 6,
                    "method": "prompts/list"
                }
            }
        ]
        
        for test_case in test_cases:
            logger.info(f"\n🧪 Test: {test_case['name']}")
            
            try:
                async with session.post(
                    f"{server_url}{endpoint}",
                    json=test_case['request'],
                    headers=headers
                ) as response:
                    logger.info(f"Status: {response.status}")
                    
                    if response.status == 200:
                        content_type = response.headers.get('content-type', '')
                        
                        if 'text/event-stream' in content_type:
                            async for line in response.content:
                                line_str = line.decode('utf-8').strip()
                                if line_str and line_str.startswith('data: '):
                                    try:
                                        data = json.loads(line_str[6:])
                                        logger.info(f"✅ Result: {json.dumps(data, indent=2)}")
                                        break
                                    except json.JSONDecodeError:
                                        pass
                        else:
                            result = await response.json()
                            logger.info(f"✅ Result: {json.dumps(result, indent=2)}")
                    else:
                        error_text = await response.text()
                        logger.error(f"❌ Error: {error_text}")
                        
            except Exception as e:
                logger.error(f"❌ Exception: {e}")

if __name__ == "__main__":
    print("🚀 Starting MCP debug test...")
    try:
        asyncio.run(test_mcp_methods())
        print("✅ Test completed!")
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
