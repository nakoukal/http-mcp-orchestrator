#!/usr/bin/env python3
"""
Test MCP Qdrant tools s opraveným workflow
=========================================

Testuje náš upravený qdrant_tools.py s MCP komunikací.
"""

import asyncio
import sys
import os

# Přidáme cestu pro import
sys.path.append('/home/ubuntu/develop/dwh-assistant')

# Explicitně nastavíme správnou URL
os.environ['QDRANT_MCP_URL'] = 'http://localhost:8083/mcp/'

async def test_mcp_qdrant_tools():
    """Test MCP Qdrant tools"""
    try:
        # Import z našeho upraveného modulu
        from tools.qdrant_tools import _call_qdrant_mcp_tool
        
        print("🧪 Testuju MCP Qdrant tools...")
        
        # Test 1: list_collections
        print("\n🔧 Test 1: list_collections")
        result = await _call_qdrant_mcp_tool("list_collections", {})
        print(f"✅ list_collections result: {result}")
        
        # Test 2: get_collection_info
        print("\n🔧 Test 2: get_collection_info")
        result = await _call_qdrant_mcp_tool("get_collection_info", {"collection_name": "dwh"})
        print(f"✅ get_collection_info result: {result}")
        
        print("\n🎉 Všechny testy prošly!")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_mcp_qdrant_tools())
