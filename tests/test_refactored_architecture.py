#!/usr/binimport asyncio
import json
import logging
import os
import sys
from typing import Dict, Any

# Add current directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
"""
Test script for refactored DWH Assistant with clean architecture
===============================================================

Tests the new architecture:
Orchestrator -> Tool Manager -> MCP Tools -> MCP Servers
"""

import asyncio
import json
import logging
import os
import sys
from typing import Dict, Any

# Add parent directory to path for imports (we're now in tests/ subdirectory)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
from openai import AsyncOpenAI

from tools.tool_manager import ToolManager
from gateway import DWHAssistantOrchestrator, QueryRequest

# Load environment - prefer .env.local for local development/testing
load_dotenv('../.env.local')  # Load local config first (parent directory)
load_dotenv('../.env')  # Then load default .env if variables not set

# Configure logging
logging.basicConfig(
    level=logging.DEBUG if os.getenv('DEBUG_MODE', 'false').lower() == 'true' else logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def detect_environment():
    """Detect if we're running in local or container environment."""
    environment = os.getenv('ENVIRONMENT', 'auto')
    
    if environment == 'local':
        return 'local'
    elif environment == 'container':
        return 'container'
    else:
        # Auto-detect based on available services
        import socket
        try:
            # Try to connect to qdrant-mcp-server (Docker hostname)
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(1)
            result = sock.connect_ex(('qdrant-mcp-server', 8083))
            sock.close()
            if result == 0:
                logger.info("🐳 Detected container environment")
                return 'container'
        except:
            pass
        
        # Try localhost
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(1)
            result = sock.connect_ex(('localhost', 8083))
            sock.close()
            if result == 0:
                logger.info("💻 Detected local environment")
                return 'local'
        except:
            pass
        
        logger.warning("⚠️ Could not detect environment, defaulting to local")
        return 'local'


def get_environment_config():
    """Get configuration based on detected environment."""
    env = detect_environment()
    
    config = {
        'environment': env,
        'qdrant_mcp_url': os.getenv('QDRANT_MCP_URL', 'http://localhost:8083/mcp/'),
        'debug_mode': os.getenv('DEBUG_MODE', 'false').lower() == 'true'
    }
    
    # Adjust URLs for local environment
    if env == 'local' and 'qdrant-mcp-server' in config['qdrant_mcp_url']:
        config['qdrant_mcp_url'] = config['qdrant_mcp_url'].replace('qdrant-mcp-server', 'localhost')
        logger.info(f"🔄 Converted URL for local environment: {config['qdrant_mcp_url']}")
    
    logger.info(f"🔧 Environment: {config['environment']}")
    logger.info(f"🔧 Qdrant MCP URL: {config['qdrant_mcp_url']}")
    logger.info(f"🔧 Debug mode: {config['debug_mode']}")
    
    return config


async def test_direct_http_communication():
    """Test direct HTTP communication with MCP server using full protocol."""
    logger.info("🌐 Testing direct HTTP communication with MCP server...")
    
    import aiohttp
    
    # Get environment-specific configuration
    config = get_environment_config()
    mcp_url = config['qdrant_mcp_url']
    
    async with aiohttp.ClientSession() as session:
        try:
            # Test root endpoint
            root_url = mcp_url.rstrip('/mcp/') + '/'
            logger.info(f"🔍 Testing root endpoint: {root_url}")
            
            async with session.get(root_url, timeout=aiohttp.ClientTimeout(total=5)) as response:
                if response.status == 200:
                    data = await response.json()
                    logger.info(f"✅ Root endpoint response: {data}")
                else:
                    logger.warning(f"⚠️ Root endpoint status: {response.status}")
            
            # Test full MCP workflow
            logger.info(f"🔍 Testing full MCP workflow: {mcp_url}")
            
            # STEP 1: Initialize MCP session
            init_request = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}},
                    "clientInfo": {"name": "test-client", "version": "1.0.0"}
                }
            }
            
            headers = {
                "Content-Type": "application/json",
                "Accept": "application/json, text/event-stream"
            }
            
            # Initialize request
            async with session.post(mcp_url, json=init_request, headers=headers, timeout=aiohttp.ClientTimeout(total=10)) as response:
                if response.status != 200:
                    error_text = await response.text()
                    logger.error(f"❌ Initialize failed {response.status}: {error_text}")
                    return False
                
                # Get session ID from headers
                session_id = response.headers.get('Mcp-Session-Id')
                if session_id:
                    headers["Mcp-Session-Id"] = session_id
                    logger.info(f"✅ Got session ID: {session_id}")
                
                # Parse SSE response for initialize result
                async for line in response.content:
                    line_str = line.decode('utf-8').strip()
                    if line_str.startswith('data: '):
                        try:
                            init_result = json.loads(line_str[6:])
                            logger.info(f"✅ Initialize result: {init_result}")
                            break
                        except json.JSONDecodeError:
                            continue
            
            # STEP 2: Send initialized notification
            notif_request = {"jsonrpc": "2.0", "method": "notifications/initialized"}
            async with session.post(mcp_url, json=notif_request, headers=headers, timeout=aiohttp.ClientTimeout(total=5)) as response:
                if response.status != 200:
                    logger.warning(f"⚠️ Initialized notification failed: {response.status}")
            
            # STEP 3: Call list_collections tool
            tool_request = {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {
                    "name": "list_collections",
                    "arguments": {}
                }
            }
            
            async with session.post(mcp_url, json=tool_request, headers=headers, timeout=aiohttp.ClientTimeout(total=10)) as response:
                if response.status == 200:
                    # Parse SSE response
                    async for line in response.content:
                        line_str = line.decode('utf-8').strip()
                        if line_str.startswith('data: '):
                            try:
                                result = json.loads(line_str[6:])
                                if 'result' in result:
                                    logger.info(f"✅ MCP tool result: {result['result']}")
                                    return True
                                elif 'error' in result:
                                    logger.error(f"❌ MCP tool error: {result['error']}")
                                    return False
                            except json.JSONDecodeError:
                                continue
                else:
                    error_text = await response.text()
                    logger.error(f"❌ Tool call error {response.status}: {error_text}")
                    return False
                    
        except Exception as e:
            logger.error(f"❌ HTTP communication error: {e}")
            return False


async def test_tool_manager():
    """Test Tool Manager functionality."""
    logger.info("🧪 Testing Tool Manager...")
    
    try:
        # Create embedding client
        embedding_client = AsyncOpenAI(
            api_key=os.getenv('OPENAI_API_KEY'),
            base_url=os.getenv('OPENAI_BASE_URL', 'https://api.openai.com/v1')
        )
        
        # Initialize tool manager
        tool_manager = ToolManager(embedding_client=embedding_client)
        success = await tool_manager.initialize()
        
        if not success:
            logger.error("❌ Tool manager initialization failed")
            return False
        
        logger.info("✅ Tool manager initialized")
        logger.info(f"📊 Available tools: {tool_manager.get_available_tools()}")
        
        # Test tool selection
        test_queries = [
            "Jak vyhledat informace o sériových číslech?",
            "What collections are available in the database?",
            "Najdi dokumentaci k DWH exportu",
            "SQL query for products table"
        ]
        
        for query in test_queries:
            logger.info(f"🔍 Analyzing query: '{query}'")
            tool_scores = await tool_manager.analyze_query_and_select_tools(query)
            
            if tool_scores:
                best_tool, confidence = tool_scores[0]
                logger.info(f"🎯 Best tool: {best_tool} (confidence: {confidence:.2f})")
            else:
                logger.warning("⚠️ No tools selected for query")
        
        # Test direct tool execution
        logger.info("🔧 Testing direct tool execution...")
        result = await tool_manager.execute_with_tool(
            tool_name="qdrant",
            operation="list_collections",
            parameters={}
        )
        logger.info(f"📋 Collections result: {json.dumps(result, indent=2)}")
        
        # Test automatic tool selection and execution
        logger.info("🎯 Testing automatic tool selection...")
        auto_result = await tool_manager.execute_with_best_tool(
            query="List available collections in Qdrant database",
            context={"source": "test"}
        )
        logger.info(f"🤖 Auto result: {json.dumps(auto_result, indent=2)}")
        
        await tool_manager.shutdown()
        logger.info("✅ Tool Manager test completed")
        return True
        
    except Exception as e:
        logger.error(f"❌ Tool Manager test failed: {e}")
        return False


async def test_orchestrator():
    """Test the full orchestrator."""
    logger.info("🎭 Testing DWH Assistant Orchestrator...")
    
    try:
        # Initialize orchestrator
        orchestrator = DWHAssistantOrchestrator()
        success = await orchestrator.initialize()
        
        if not success:
            logger.error("❌ Orchestrator initialization failed")
            return False
        
        logger.info("✅ Orchestrator initialized")
        
        # Test status
        status = await orchestrator.get_tool_status()
        logger.info(f"📊 Orchestrator status: {json.dumps(status, indent=2)}")
        
        # Test query processing
        test_queries = [
            {
                "query": "Jaké kolekce jsou dostupné v databázi?",
                "description": "Czech query for database collections"
            },
            {
                "query": "How to search for serial numbers in DWH?",
                "description": "English query about serial numbers"
            },
            {
                "query": "Vyhledej dokumentaci o exportu dat",
                "description": "Czech semantic search query"
            }
        ]
        
        for test_case in test_queries:
            logger.info(f"🔍 Testing: {test_case['description']}")
            
            request = QueryRequest(
                query=test_case["query"],
                include_raw_data=True
            )
            
            result = await orchestrator.process_query(request)
            
            logger.info(f"✅ Query result:")
            logger.info(f"   Success: {result.get('success', False)}")
            logger.info(f"   Tool: {result.get('tool_used', 'unknown')}")
            
            if result.get("success"):
                if "answer" in result:
                    logger.info(f"   Answer: {result['answer'][:200]}...")
                else:
                    logger.info(f"   Result: {str(result.get('result', 'No result'))[:200]}...")
            else:
                logger.warning(f"   Error: {result.get('error', 'Unknown error')}")
            
            logger.info("---")
        
        await orchestrator.shutdown()
        logger.info("✅ Orchestrator test completed")
        return True
        
    except Exception as e:
        logger.error(f"❌ Orchestrator test failed: {e}")
        return False


async def run_all_tests():
    """Run all tests with environment detection."""
    logger.info("🚀 Starting refactored DWH Assistant tests...")
    
    # Display environment configuration
    config = get_environment_config()
    logger.info(f"🌍 Environment: {config['environment']}")
    logger.info(f"🔗 MCP URL: {config['qdrant_mcp_url']}")
    
    # Check environment
    required_env_vars = ['OPENAI_API_KEY']
    missing_vars = [var for var in required_env_vars if not os.getenv(var)]
    
    if missing_vars:
        logger.error(f"❌ Missing required environment variables: {missing_vars}")
        return False
    
    logger.info("✅ Environment variables check passed")
    
    # Run tests
    tests = [
        ("Direct HTTP Communication", test_direct_http_communication),
        ("Tool Manager", test_tool_manager),
        ("Orchestrator", test_orchestrator)
    ]
    
    results = []
    
    for test_name, test_func in tests:
        logger.info(f"\n{'='*50}")
        logger.info(f"🧪 Running {test_name} Test")
        logger.info(f"{'='*50}")
        
        try:
            success = await test_func()
            results.append((test_name, success))
            
            if success:
                logger.info(f"✅ {test_name} test PASSED")
            else:
                logger.error(f"❌ {test_name} test FAILED")
        except Exception as e:
            logger.error(f"❌ {test_name} test CRASHED: {e}")
            results.append((test_name, False))
    
    # Summary
    logger.info(f"\n{'='*50}")
    logger.info("📊 TEST SUMMARY")
    logger.info(f"{'='*50}")
    
    passed = sum(1 for _, success in results if success)
    total = len(results)
    
    for test_name, success in results:
        status = "PASS" if success else "FAIL"
        logger.info(f"   {test_name}: {status}")
    
    logger.info(f"\nOverall: {passed}/{total} tests passed")
    
    if passed == total:
        logger.info("🎉 ALL TESTS PASSED!")
        return True
    else:
        logger.error("❌ Some tests failed")
        return False


if __name__ == "__main__":
    success = asyncio.run(run_all_tests())
    exit(0 if success else 1)
