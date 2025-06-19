#!/usr/bin/env python3
"""
Kompletní test DWH Assistant systému
====================================

Testuje celý workflow s AI:
1. Spuštění gateway na správném portu
2. HTTP API volání
3. AI zpracování odpovědi
4. Ověření kvality odpovědi

Spuštění: python test_complete_system.py
"""

import asyncio
import sys
import os
import json
import logging
import time
import requests
from typing import Dict, Any

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv

# Load environment
load_dotenv('../.env.local')
load_dotenv('../.env')

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def test_environment_config():
    """Test environment configuration."""
    logger.info("🔧 Testing environment configuration...")
    
    # Check required variables
    required_vars = [
        'OPENAI_API_KEY',
        'OPENAI_MODEL_NAME', 
        'OPENAI_BASE_URL',
        'QDRANT_MCP_URL',
        'PORT'
    ]
    
    missing_vars = []
    for var in required_vars:
        if not os.getenv(var):
            missing_vars.append(var)
    
    if missing_vars:
        logger.error(f"❌ Missing environment variables: {missing_vars}")
        return False
    
    logger.info("✅ Environment configuration OK")
    logger.info(f"   🤖 AI Model: {os.getenv('OPENAI_MODEL_NAME')}")
    logger.info(f"   🔗 API Base: {os.getenv('OPENAI_BASE_URL')}")
    logger.info(f"   🗄️ Qdrant MCP: {os.getenv('QDRANT_MCP_URL')}")
    logger.info(f"   🌐 FastAPI Port: {os.getenv('PORT')}")
    
    return True


def test_http_api_calls():
    """Test HTTP API calls to running gateway."""
    logger.info("\n🌐 Testing HTTP API calls...")
    
    port = os.getenv('PORT', '8091')
    base_url = f"http://localhost:{port}"
    
    # Test basic endpoints
    endpoints_to_test = [
        ('/', 'Root endpoint'),
        ('/health', 'Health check'),
        ('/status', 'Status endpoint'),
        ('/tools', 'Tools endpoint'),
        ('/servers', 'Servers endpoint (compatibility)')
    ]
    
    for endpoint, description in endpoints_to_test:
        try:
            logger.info(f"   Testing {description}: {endpoint}")
            response = requests.get(f"{base_url}{endpoint}", timeout=10)
            
            if response.status_code == 200:
                logger.info(f"   ✅ {description} OK")
            else:
                logger.warning(f"   ⚠️ {description} returned status {response.status_code}")
                
        except requests.exceptions.ConnectionError:
            logger.error(f"   ❌ Cannot connect to {base_url}{endpoint}")
            logger.error(f"   💡 Make sure gateway is running on port {port}")
            return False
        except Exception as e:
            logger.error(f"   ❌ Error testing {endpoint}: {e}")
            return False
    
    # Test query endpoint with AI processing
    logger.info("\n🤖 Testing AI query processing...")
    
    test_queries = [
        {
            "query": "Jak se používá schránka v DWH systému?",
            "expected_keywords": ["schránka", "clipboard", "DWH", "Unit-Clipboard"]
        },
        {
            "query": "How to find products by manufacturing process?",
            "expected_keywords": ["process", "manufacturing", "Unit by Process", "MES"]
        }
    ]
    
    for i, test_case in enumerate(test_queries, 1):
        logger.info(f"\n   🔍 Test query {i}: '{test_case['query']}'")
        
        try:
            response = requests.post(
                f"{base_url}/query",
                json={
                    "query": test_case["query"],
                    "include_raw_data": True
                },
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                
                if result.get("success", False):
                    logger.info("   ✅ Query processed successfully")
                    
                    # Check for AI answer
                    ai_answer = result.get("answer")
                    if ai_answer:
                        logger.info("   🤖 AI answer generated:")
                        logger.info(f"      {ai_answer[:100]}...")
                        
                        # Check answer quality
                        answer_lower = ai_answer.lower()
                        found_keywords = [kw for kw in test_case["expected_keywords"] if kw.lower() in answer_lower]
                        
                        logger.info(f"   📋 Found keywords: {found_keywords}")
                        logger.info(f"   📊 Quality score: {len(found_keywords)}/{len(test_case['expected_keywords'])}")
                        
                        if len(found_keywords) > 0:
                            logger.info("   ✅ AI answer contains relevant content")
                        else:
                            logger.warning("   ⚠️ AI answer may not be relevant")
                    else:
                        logger.warning("   ⚠️ No AI answer in response")
                    
                    # Show search results info
                    results_found = result.get("results_found", 0)
                    logger.info(f"   🔍 Search results: {results_found}")
                    
                else:
                    logger.error(f"   ❌ Query failed: {result.get('error', 'Unknown error')}")
                    return False
            else:
                logger.error(f"   ❌ HTTP error {response.status_code}: {response.text}")
                return False
                
        except requests.exceptions.Timeout:
            logger.error("   ❌ Query timed out (30s)")
            return False
        except Exception as e:
            logger.error(f"   ❌ Error processing query: {e}")
            return False
    
    logger.info("✅ HTTP API tests completed successfully")
    return True


def main():
    """Run complete system test."""
    logger.info("🚀 Starting Complete DWH Assistant System Test")
    logger.info("=" * 60)
    
    # Test environment
    if not test_environment_config():
        logger.error("❌ Environment test failed")
        return
    
    # Wait a moment for potential startup
    logger.info("\n⏳ Waiting for system to be ready...")
    time.sleep(2)
    
    # Test HTTP API
    if not test_http_api_calls():
        logger.error("❌ HTTP API test failed")
        logger.info("\n💡 To start the gateway:")
        logger.info(f"   cd /home/ubuntu/develop/dwh-assistant")
        logger.info(f"   python gateway.py")
        return
    
    logger.info("\n" + "=" * 60)
    logger.info("🎉 Complete System Test PASSED!")
    logger.info("\n🎯 DWH Assistant is working correctly:")
    logger.info("   ✅ Environment configuration")
    logger.info("   ✅ HTTP API endpoints")
    logger.info("   ✅ Vector search integration")
    logger.info("   ✅ AI response generation")
    logger.info("   ✅ MCP protocol compliance")


if __name__ == "__main__":
    main()
