#!/usr/bin/env python3
"""
Debug test - zkontroluje výsledky z nástrojů
"""

import asyncio
import sys
import os
import json
import logging

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
from tools.tool_manager import ToolManager
from openai import AsyncOpenAI

# Load environment
load_dotenv('../.env.local')
load_dotenv('../.env')

# Configure logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)


async def debug_tool_results():
    """Debug tool results to see what's happening."""
    
    logger.info("🔍 Debugging tool results...")
    
    # Create embedding client
    embedding_client = AsyncOpenAI(
        api_key=os.getenv('OPENAI_API_KEY'),
        base_url=os.getenv('OPENAI_BASE_URL', 'https://api.openai.com/v1')
    )
    
    # Initialize tool manager
    tool_manager = ToolManager(embedding_client=embedding_client)
    
    try:
        success = await tool_manager.initialize()
        if not success:
            logger.error("❌ Failed to initialize tool manager")
            return
        
        logger.info("✅ Tool manager initialized")
        
        # Test query
        query = "Jak se používá schránka v DWH systému?"
        logger.info(f"🔍 Testing query: '{query}'")
        
        # Execute with best tool
        result = await tool_manager.execute_with_best_tool(
            query=query,
            context=None
        )
        
        logger.info("🔧 Raw tool result:")
        logger.info(json.dumps(result, indent=2, ensure_ascii=False))
        
        # Check success
        logger.info(f"✅ Success: {result.get('success', False)}")
        
        # Check result content
        result_content = result.get("result", {})
        if isinstance(result_content, dict) and "content" in result_content:
            content = result_content["content"]
            if content and len(content) > 0:
                text_content = content[0].get("text", "")
                if text_content:
                    try:
                        parsed = json.loads(text_content)
                        results = parsed.get("results", [])
                        logger.info(f"📊 Found {len(results)} search results")
                        if results:
                            logger.info("✅ Search results found - AI processing should trigger")
                        else:
                            logger.warning("⚠️ No search results found")
                    except json.JSONDecodeError:
                        logger.warning("⚠️ Could not parse text content as JSON")
                else:
                    logger.warning("⚠️ No text content in result")
            else:
                logger.warning("⚠️ No content in result")
        else:
            logger.warning("⚠️ Result format unexpected")
        
    except Exception as e:
        logger.error(f"❌ Debug failed: {e}")
    finally:
        await tool_manager.shutdown()


if __name__ == "__main__":
    asyncio.run(debug_tool_results())
