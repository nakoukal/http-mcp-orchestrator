#!/usr/bin/env python3
"""
Test MCP bez session ID
========================

Zkouší volat MCP metody bez session ID header.
"""

import asyncio
import json
import aiohttp
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_mcp_no_session():
    """Test MCP metod bez session ID"""
    server_url = "http://localhost:8083/mcp"
    
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream"
    }
    
    async with aiohttp.ClientSession() as session:
        # Test initialize bez session
        init_request = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "test", "version": "1.0.0"}
            }
        }
        
        logger.info("🧪 Test initialize bez session ID...")
        async with session.post(server_url, json=init_request, headers=headers) as response:
            logger.info(f"Initialize status: {response.status}")
            if response.status == 200:
                # Read SSE response
                async for line in response.content:
                    line_str = line.decode('utf-8').strip()
                    if line_str and line_str.startswith('data: '):
                        data = json.loads(line_str[6:])
                        logger.info(f"Init result: {json.dumps(data, indent=2)}")
                        break
        
        # Test tools/list v NOVÉM session request bez session ID
        logger.info("\n🧪 Test tools/list v novém request bez session ID...")
        tools_request = {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/list"
        }
        
        async with session.post(server_url, json=tools_request, headers=headers) as response:
            logger.info(f"Tools status: {response.status}")
            if response.status == 200:
                async for line in response.content:
                    line_str = line.decode('utf-8').strip()
                    if line_str and line_str.startswith('data: '):
                        data = json.loads(line_str[6:])
                        logger.info(f"Tools result: {json.dumps(data, indent=2)}")
                        break
            else:
                error = await response.text()
                logger.error(f"Tools error: {error}")
        
        # Test kombinovaný request - initialize + tools/list v jednom
        logger.info("\n🧪 Test kombinace initialize + tools/list...")
        combined_requests = [
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "test", "version": "1.0.0"}
                }
            },
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/list"
            }
        ]
        
        # Poslat jako batch request
        async with session.post(server_url, json=combined_requests, headers=headers) as response:
            logger.info(f"Batch status: {response.status}")
            text = await response.text()
            logger.info(f"Batch response: {text}")

if __name__ == "__main__":
    asyncio.run(test_mcp_no_session())
