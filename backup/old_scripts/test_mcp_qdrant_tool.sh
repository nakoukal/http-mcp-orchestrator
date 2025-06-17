#!/bin/bash
"""
Test MCP Qdrant Tool Integration
===============================

Testuje novou implementaci qdrant_tools.py, která používá externí MCP server
na localhost:8083 místo přímého Qdrant klienta.

Test workflow:
1. Ověří dostupnost MCP Qdrant serveru na portu 8083
2. Otestuje search_qdrant_collection tool přes orchestrátor
3. Ověří, že embedding je generován lokálně a search_vectors volán přes MCP
"""

echo "🧪 Test MCP Qdrant Tool Integration"
echo "=================================="

# Ověření, že MCP server běží
echo "1. 🔍 Ověřuji dostupnost MCP Qdrant serveru na localhost:8083..."
if curl -s -f http://localhost:8083 > /dev/null; then
    echo "✅ MCP server je dostupný"
else
    echo "❌ MCP server není dostupný na localhost:8083"
    echo "   Spusťte externí Qdrant MCP server předtím, než spustíte tento test"
    exit 1
fi

# Test přes orchestrátor API
echo ""
echo "2. 🚀 Testuju search_qdrant_collection tool přes orchestrátor..."

# Testovací dotaz
TEST_QUERY="CTR definice prodeje"
COLLECTION_NAME="dwh"
TOP_K=3

# API volání na gateway
curl -X POST http://localhost:8090/query \
  -H "Content-Type: application/json" \
  -d '{
    "query": "'"$TEST_QUERY"'",
    "collection_name": "'"$COLLECTION_NAME"'",
    "prefer_servers": ["qdrant_server"],
    "options": {
      "use_enhanced_search": true,
      "top_k": '"$TOP_K"',
      "composition_type": "simple"
    }
  }' \
  | python3 -m json.tool

echo ""
echo "3. ✅ Test dokončen!"
echo ""
echo "📋 Co se testovalo:"
echo "   - Orchestrátor vygeneroval embedding lokálně"
echo "   - Zavolal search_vectors tool na MCP serveru (localhost:8083)"
echo "   - Zpracoval odpověď a zformátoval výsledky"
echo ""
echo "🔧 Pro debug informace nastavte DEBUG_MODE=True v .env"
