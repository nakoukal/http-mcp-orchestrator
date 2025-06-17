#!/bin/bash
# Jednoduchý test API s čitelným výstupem

echo "=========================================="
echo "  DWH Assistant API - Praktické příklady"
echo "=========================================="

# Test dostupnosti
echo "🔍 Testování dostupnosti DWH Assistant..."
if curl -s http://localhost:8090/ > /dev/null; then
    echo "✅ DWH Assistant je dostupný!"
else
    echo "❌ DWH Assistant není dostupný!"
    exit 1
fi

echo ""
echo "===========================================" 
echo "  1. Seznam všech kolekcí"
echo "==========================================="
echo "📤 Dotaz: 'Jaké kolekce máme v databázi?'"
echo ""

curl -s -X POST "http://localhost:8090/query" \
  -H "Content-Type: application/json" \
  -d '{"text": "Jaké kolekce máme v databázi?"}' | \
  python3 -c "
import json, sys
try:
    data = json.load(sys.stdin)
    print('🔧 Použitý server:', ', '.join(data.get('orchestration_info', {}).get('servers_used', ['Neznámý'])))
    print('📊 Počet kolekcí:', str(data.get('response', '')).count('\"name\"'))
    print('📋 První kolekce:', json.loads(data.get('response', '{}'))['collections'][0]['name'] if 'collections' in json.loads(data.get('response', '{}')) else 'Nenalezeno')
except Exception as e:
    print('❌ Chyba:', str(e))
"

echo ""
echo "===========================================" 
echo "  2. Informace o konkrétní kolekci"
echo "==========================================="
echo "📤 Dotaz: 'Informace o kolekci vision'"
echo ""

curl -s -X POST "http://localhost:8090/query" \
  -H "Content-Type: application/json" \
  -d '{"text": "Informace o kolekci vision"}' | \
  python3 -c "
import json, sys
try:
    data = json.load(sys.stdin)
    response_data = json.loads(data.get('response', '{}'))
    print('🔧 Použitý server:', ', '.join(data.get('orchestration_info', {}).get('servers_used', ['Neznámý'])))
    print('📝 Název kolekce:', response_data.get('name', 'Neznámý'))
    print('📊 Počet dokumentů:', response_data.get('points_count', 0))
    print('✅ Status:', response_data.get('status', 'Neznámý'))
except Exception as e:
    print('❌ Chyba:', str(e))
"

echo ""
echo "===========================================" 
echo "  3. Test s kontextem"
echo "==========================================="
echo "📤 Dotaz: 'Kolik máme dokumentů?' (s kontextem)"
echo ""

curl -s -X POST "http://localhost:8090/query" \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Kolik máme dokumentů?", 
    "context": {"domain": "data_warehouse", "user_type": "analyst"}
  }' | \
  python3 -c "
import json, sys
try:
    data = json.load(sys.stdin)
    print('🔧 Použitý server:', ', '.join(data.get('orchestration_info', {}).get('servers_used', ['Neznámý'])))
    print('🎯 Úspěch:', '✅' if data.get('success') else '❌')
    print('📊 Typ odpovědi:', 'Seznam kolekcí' if 'collections' in data.get('response', '') else 'Jiný')
except Exception as e:
    print('❌ Chyba:', str(e))
"

echo ""
echo "=========================================="
echo "🎯 Testy dokončeny!"
echo "📁 Logy najdete v logs/gateway.log"
echo "=========================================="
