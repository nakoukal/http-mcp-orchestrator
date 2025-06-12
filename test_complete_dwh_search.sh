#!/bin/bash
# Kompletní test DWH vyhledávání s konkrétními otázkami a ověřením odpovědí

echo "=========================================="
echo "  Kompletní DWH Vyhledávací Test"
echo "=========================================="

# Vytvoření logs složky
mkdir -p logs

# Definice log souboru
COMPLETE_LOG="logs/complete_dwh_test.log"
echo "$(date): Zahájení kompletního DWH testu" >> "$COMPLETE_LOG"

# Kontrola Gateway
echo "🔍 Kontroluji dostupnost MCP Gateway..."
if ! curl -s "http://localhost:8090/" > /dev/null; then
    echo "❌ MCP Gateway není dostupný na portu 8090!"
    echo "   Spusťte gateway pomocí: python gateway.py"
    exit 1
fi
echo "✅ MCP Gateway je dostupný!"

# Test funkce pro komplexní vyhledávání
test_dwh_search() {
    local test_num="$1"
    local question="$2" 
    local expected_keywords="$3"
    local description="$4"
    
    echo ""
    echo "===========================================" 
    echo "  Test $test_num: $description"
    echo "==========================================="
    echo "📤 Otázka: '$question'"
    echo "🔍 Očekávané klíčové slovo: $expected_keywords"
    echo ""
    
    # Odeslání dotazu s prefer_servers pro zajištění správného routingu
    response=$(curl -s -X POST "http://localhost:8090/query" \
        -H "Content-Type: application/json" \
        -d "{\"text\": \"$question\", \"prefer_servers\": [\"qdrant_server\"]}")
    
    # Uložení odpovědi do logu pro detailní analýzu
    echo "$(date): Test $test_num - Question: $question" >> "$COMPLETE_LOG"
    echo "Response: $response" >> "$COMPLETE_LOG"
    echo "---" >> "$COMPLETE_LOG"
    
    # Analýza odpovědi
    if echo "$response" | grep -q '"success":\s*true'; then
        echo "✅ Dotaz byl úspěšně zpracován"
        
        # Extrakce serveru a nástroje
        server_used=$(echo "$response" | python3 -c "
import sys, json
try:
    data = json.load(sys.stdin)
    print(data.get('orchestration_info', {}).get('primary_server', 'unknown'))
except:
    print('unknown')
" 2>/dev/null)
        
        tool_used=$(echo "$response" | python3 -c "
import sys, json
try:
    data = json.load(sys.stdin)
    details = data.get('metadata', {}).get('server_details', [])
    if details and len(details) > 0:
        print(details[0].get('tool_description', 'unknown')[:50])
    else:
        print('unknown')
except:
    print('unknown')
" 2>/dev/null)
        
        echo "🔧 Použitý server: $server_used"
        echo "🛠️ Použitý nástroj: $tool_used..."
        
        # Extrakce odpovědi
        actual_response=$(echo "$response" | python3 -c "
import sys, json
try:
    data = json.load(sys.stdin)
    resp = data.get('response', '')
    if isinstance(resp, dict):
        if 'results' in resp:
            print(f\"Nalezeno {resp.get('total_found', 0)} výsledků\")
            for i, result in enumerate(resp['results'][:2]):
                payload = result.get('payload', {})
                text = payload.get('text', '')[:200]
                print(f\"Výsledek {i+1}: {text}...\")
        elif 'error' in resp:
            print(f\"Chyba: {resp['error']}\")
        else:
            print(str(resp)[:300])
    else:
        print(str(resp)[:300])
except Exception as e:
    print(f'Parse error: {e}')
" 2>/dev/null)
        
        echo ""
        echo "📊 Odpověď:"
        echo "$actual_response"
        echo ""
        
        # Kontrola očekávaných klíčových slov
        if echo "$actual_response" | grep -qi "$expected_keywords"; then
            echo "🎯 ✅ Nalezeno očekávané klíčové slovo: '$expected_keywords'"
            echo "$(date): Test $test_num - SUCCESS - Found keyword: $expected_keywords" >> "$COMPLETE_LOG"
            return 0
        else
            echo "⚠️  Očekávané klíčové slovo '$expected_keywords' nebylo nalezeno v odpovědi"
            echo "$(date): Test $test_num - PARTIAL - No keyword match" >> "$COMPLETE_LOG"
            return 1
        fi
    else
        echo "❌ Dotaz selhal nebo vrátil chybu"
        echo "$response" | head -3
        echo "$(date): Test $test_num - FAILED" >> "$COMPLETE_LOG"
        return 2
    fi
}

# Spuštění testů s konkrétními otázkami na CTR dohledávky
echo ""
echo "🚀 Spouštím série testů DWH vyhledávání..."

# Test 1: Single Unit report
test_dwh_search "1" "Jak funguje Single Unit report v CTR?" "Single Unit" "Single Unit Report"

# Test 2: Dohledávky expedic  
test_dwh_search "2" "Jak řešit nefungující dohledávky expedic v CTR?" "expedic" "Nefungující dohledávky expedic"

# Test 3: Component report
test_dwh_search "3" "Co je Component report v CTR systému?" "Component" "Component Report"

# Test 4: Measurement report
test_dwh_search "4" "Jak používat Measurement report pro dohledávky?" "Measurement" "Measurement Report"

# Test 5: PSQ QMS dohledávky
test_dwh_search "5" "Jak zadávat dohledávky přes PSQ QMS?" "PSQ" "PSQ QMS postupy"

# Test 6: Atributivní chyby
test_dwh_search "6" "Co jsou atributivní chyby v dohledávkách?" "atributivní" "Atributivní chyby"

# Test 7: Balení součástek
test_dwh_search "7" "Jak fungují dohledávky balení součástek OK/NOK?" "balení" "Balení součástek"

# Test 8: Souvislosti chyb a komponent
test_dwh_search "8" "Jak najít souvislost mezi chybou a komponentou?" "souvislost" "Souvislosti chyb"

echo ""
echo "=========================================="
echo "  SHRNUTÍ KOMPLETNÍHO TESTU"
echo "=========================================="
echo "🎯 Všechny testy dokončeny!"
echo "📁 Detailní logy uloženy v: $COMPLETE_LOG"
echo "🔍 Pro analýzu odpovědí použijte:"
echo "   tail -f $COMPLETE_LOG"
echo ""

# Celkové statistiky
successful_tests=$(grep -c "SUCCESS" "$COMPLETE_LOG" 2>/dev/null || echo "0")
partial_tests=$(grep -c "PARTIAL" "$COMPLETE_LOG" 2>/dev/null || echo "0")
failed_tests=$(grep -c "FAILED" "$COMPLETE_LOG" 2>/dev/null || echo "0")

echo "📊 Statistiky:"
echo "   ✅ Úspěšné testy: $successful_tests"
echo "   ⚠️  Částečné testy: $partial_tests" 
echo "   ❌ Neúspěšné testy: $failed_tests"

echo ""
echo "$(date): Kompletní DWH test dokončen" >> "$COMPLETE_LOG"