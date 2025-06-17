#!/usr/bin/env python3
"""
Komplexní test MCP Qdrant workflow
==================================

Testuje celý workflow: embeddings → search_vectors
"""

import asyncio
import sys
import os

# Přidáme cestu pro import
sys.path.append('/home/ubuntu/develop/dwh-assistant')

# Explicitně nastavíme správnou URL
os.environ['QDRANT_MCP_URL'] = 'http://localhost:8083/mcp/'

async def test_complete_workflow():
    """Test kompletního MCP workflow s embeddings"""
    try:
        # Import z našeho upraveného modulu
        from tools.qdrant_tools import _call_qdrant_mcp_tool
        
        print("🧪 Testuju kompletní MCP workflow...")
        
        # Test 1: list_collections
        print("\n🔧 Test 1: list_collections")
        result = await _call_qdrant_mcp_tool("list_collections", {})
        print(f"✅ Nalezeno {result['content'][0]['text'].count('name')} kolekcí")
        
        # Test 2: search_vectors s test vektorem (správná dimenze 1024)
        print("\n🔧 Test 2: search_vectors s test vektorem")
        test_vector = [0.1] * 1024  # Cohere embed-multilingual-v3 má 1024 dimenzí
        
        try:
            result = await _call_qdrant_mcp_tool("search_vectors", {
                "collection_name": "dwh",
                "query_vector": test_vector,
                "limit": 3
            })
            
            if result.get('isError', False):
                print(f"❌ Search error: {result['content'][0]['text']}")
            else:
                print(f"✅ Search successful! Result: {result['content'][0]['text'][:200]}...")
                
        except Exception as e:
            print(f"❌ Search exception: {e}")
        
        # Test 3: get_collection_info pro dwh
        print("\n🔧 Test 3: get_collection_info pro dwh")
        result = await _call_qdrant_mcp_tool("get_collection_info", {"collection_name": "dwh"})
        
        import json
        info = json.loads(result['content'][0]['text'])
        print(f"✅ Collection dwh: {info['points_count']} points, status: {info['status']}")
        print(f"   Fields: {', '.join(info['payload_schema']['detected_fields'])}")
        
        print("\n🎉 Kompletní MCP workflow úspěšný!")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_complete_workflow())
