#!/bin/bash
# Test embedding logiky s detailní analýzou a nižším score_threshold

echo "=========================================="
echo "  Detailní Embedding Test s optimalizací"
echo "=========================================="

# Vytvoření logs složky
mkdir -p logs
DETAILED_LOG="logs/detailed_responses.log"
echo "$(date): Start detailního embedding testu" > "$DETAILED_LOG"

echo "🔍 Test 1: Informace o DWH kolekci"
response1=$(curl -s -X POST "http://localhost:8090/query" \
    -H "Content-Type: application/json" \
    -d '{"text": "Informace o kolekci dwh", "prefer_servers": ["qdrant_server"]}')

echo "Test 1 Response:" >> "$DETAILED_LOG"
echo "$response1" >> "$DETAILED_LOG"
echo "---" >> "$DETAILED_LOG"

points_count=$(echo "$response1" | python3 -c "
import sys, json
try:
    data = json.load(sys.stdin)
    resp = data.get('response', '')
    if isinstance(resp, dict) and 'points_count' in resp:
        print(resp['points_count'])
    else:
        print('unknown')
except:
    print('error')
")

echo "✅ DWH kolekce má $points_count dokumentů"

echo ""
echo "🔍 Test 2: Embedding vyhledávání s optimalizovanými parametry"

# Test s explicitním voláním enhanced search pomocí speciálního dotazu
response2=$(curl -s -X POST "http://localhost:8090/query" \
    -H "Content-Type: application/json" \
    -d '{"text": "vyhledej Single Unit report v dwh", "prefer_servers": ["qdrant_server"]}')

echo "Test 2 Response:" >> "$DETAILED_LOG"
echo "$response2" >> "$DETAILED_LOG"
echo "---" >> "$DETAILED_LOG"

echo "📊 Analýza embedding vyhledávání:"
echo "$response2" | python3 -c "
import sys, json
try:
    data = json.load(sys.stdin)
    resp = data.get('response', '')
    
    # Check if it's enhanced search result
    if isinstance(resp, dict):
        if 'total_found' in resp:
            print(f'   📈 Celkem nalezeno: {resp.get(\"total_found\", 0)} výsledků')
            if resp.get('results'):
                for i, result in enumerate(resp['results'][:3]):
                    score = result.get('score', 0)
                    payload = result.get('payload', {})
                    text = payload.get('text', '')[:100].replace('\n', ' ')
                    print(f'   🎯 Výsledek {i+1}: Score={score:.3f}, Text=\"{text}...\"')
            else:
                print('   ⚠️  Žádné výsledky nad score_threshold')
        elif 'error' in resp:
            print(f'   ❌ Chyba: {resp[\"error\"]}')
        else:
            print(f'   📝 Odpověď: {str(resp)[:200]}...')
    else:
        print(f'   📄 Raw response: {str(resp)[:200]}...')
        
    # Check orchestration info
    orch_info = data.get('orchestration_info', {})
    server = orch_info.get('primary_server', 'unknown')
    print(f'   🔧 Server použitý: {server}')
    
    # Check tool used
    metadata = data.get('metadata', {})
    server_details = metadata.get('server_details', [])
    if server_details:
        tool_desc = server_details[0].get('tool_description', '')
        if 'enhanced' in tool_desc.lower():
            print('   🚀 Použit enhanced search s embeddings!')
        else:
            print(f'   🛠️  Nástroj: {tool_desc[:50]}...')
    
except Exception as e:
    print(f'   💥 Parse error: {e}')
"

echo ""
echo "🔍 Test 3: Přímý test s CTR klíčovými slovy"
response3=$(curl -s -X POST "http://localhost:8090/query" \
    -H "Content-Type: application/json" \
    -d '{"text": "CTR dohledávky expedic nefungující", "prefer_servers": ["qdrant_server"]}')

echo "Test 3 Response:" >> "$DETAILED_LOG"
echo "$response3" >> "$DETAILED_LOG"
echo "---" >> "$DETAILED_LOG"

echo "📊 CTR klíčová slova test:"
echo "$response3" | python3 -c "
import sys, json
try:
    data = json.load(sys.stdin)
    resp = data.get('response', '')
    
    if isinstance(resp, dict) and 'total_found' in resp:
        found = resp.get('total_found', 0)
        print(f'   🎯 Nalezeno: {found} CTR dokumentů')
        if found > 0:
            print('   ✅ Embedding vyhledávání FUNGUJE!')
        else:
            print('   ⚠️  Možná potřeba snížit score_threshold')
    else:
        print(f'   📝 Neočekávaná odpověď: {str(resp)[:100]}...')
except Exception as e:
    print(f'   💥 Error: {e}')
"

echo ""
echo "=========================================="
echo "  SHRNUTÍ EMBEDDING TESTŮ"
echo "=========================================="
echo "📁 Detailní logy: $DETAILED_LOG"
echo "🔧 Embedding model: $(grep EMBEDDING_API_MODEL .env 2>/dev/null || echo 'Nenalezen')"
echo "📊 DWH kolekce: $points_count dokumentů"
echo ""
echo "💡 Doporučení:"
echo "   - Pokud jsou všechny výsledky prázdné, zkuste snížit score_threshold"
echo "   - Ověřte, že embedding model je správně nakonfigurován"
echo "   - Zkontrolujte, že dokumenty v DWH mají textový obsah"
echo ""