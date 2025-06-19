#!/usr/bin/env python3
"""
Rychlý test inicializace nástroje
"""

import asyncio
import sys
import os
import logging

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
from openai import AsyncOpenAI
from tools.qdrant_mcp_tool import QdrantMCPTool

load_dotenv('../.env.local')
load_dotenv('../.env')

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def test_quick_init():
    """Quick initialization test."""
    logger.info("🔧 Testing tool initialization...")
    
    embedding_client = AsyncOpenAI(
        api_key=os.getenv('OPENAI_API_KEY'),
        base_url=os.getenv('OPENAI_BASE_URL')
    )
    
    tool = QdrantMCPTool(
        server_url=os.getenv('QDRANT_MCP_URL'),
        embedding_client=embedding_client
    )
    
    success = await tool.initialize()
    logger.info(f"✅ Initialization: {'SUCCESS' if success else 'FAILED'}")
    
    await tool.shutdown()


if __name__ == "__main__":
    asyncio.run(test_quick_init())
