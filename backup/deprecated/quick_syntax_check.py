#!/usr/bin/env python3
"""
Quick syntax check pro nový qdrant_tools.py
"""

import sys
import os

# Add project path
sys.path.insert(0, '/home/ubuntu/develop/dwh-assistant')

def test_imports():
    """Test všech importů"""
    print("🔍 Testování importů...")
    
    try:
        print("  📦 aiohttp...", end=' ')
        import aiohttp
        print("✅")
    except Exception as e:
        print(f"❌ {e}")
        return False
    
    try:
        print("  📦 servers.qdrant_server...", end=' ')
        from servers.qdrant_server import server
        print("✅")
    except Exception as e:
        print(f"❌ {e}")
        return False
    
    try:
        print("  📦 tools.qdrant_tools...", end=' ')
        from tools.qdrant_tools import _call_qdrant_mcp_tool, QDRANT_MCP_URL
        print("✅")
        print(f"      📡 MCP URL: {QDRANT_MCP_URL}")
    except Exception as e:
        print(f"❌ {e}")
        return False
    
    return True

def test_config():
    """Test konfigurace"""
    print("\n⚙️ Testování konfigurace...")
    
    from tools.qdrant_tools import QDRANT_MCP_URL, QDRANT_MCP_ENDPOINT, debug_mode
    
    print(f"  📡 MCP URL: {QDRANT_MCP_URL}")
    print(f"  🛤️ MCP Endpoint: {QDRANT_MCP_ENDPOINT}")
    print(f"  🐛 Debug mode: {debug_mode}")
    
    return True

if __name__ == "__main__":
    print("🧪 Quick Syntax Check - MCP Qdrant Tool")
    print("=" * 40)
    
    success = test_imports()
    if success:
        test_config()
        print("\n✅ Všechny kontroly prošly!")
    else:
        print("\n❌ Některé kontroly selhaly!")
        sys.exit(1)
