#!/bin/bash
# Test API dotazů zaměřených na DWH (Data Warehouse) kolekci
# Testuje dotazy na Core Trace Reporting (CTR) dohledávky a reporty

echo "=========================================="
echo "  MCP Gateway API - CTR DWH Testy"
echo "=========================================="
echo ""

# Vytvoření logs složky
mkdir -p logs

# Definice log souboru
API_LOG="logs/api_examples.log"
echo "$(date): Zahájení API testů" >> "$API_LOG"

# Funkce pro formátovaný výstup
print_section() {
    echo ""
    echo "===========================================" 
    echo "  $1"
    echo "==========================================="
    echo ""
}

# Funkce pro dotaz s formátovaným výstupem
query_api() {
    local title="$1"
    local query="$2"
    local extra_params="$3"
    
    print_section "$title"
    echo "📤 Dotaz: '$query'"
    echo ""
    echo "🔄 Odesílám dotaz..."
    
    # Sestavení JSON payload
    if [ -n "$extra_params" ]; then
        json_payload="{\"text\": \"$query\", $extra_params}"
    else
        json_payload="{\"text\": \"$query\"}"
    fi
    
    echo "📋 JSON payload: $json_payload"
    echo ""
    
    # Odeslání dotazu
    response=$(curl -s -X POST "http://localhost:8090/query" \
        -H "Content-Type: application/json" \
        -d "$json_payload")
    
    # Kontrola odpovědi
    if [ $? -eq 0 ]; then
        echo "✅ Odpověď přijata:"
        echo ""
        
        # Extrakce klíčových informací
        echo "🔧 Použitý server:"
        echo "$response" | python3 -c "
import sys, json
try:
    data = json.load(sys.stdin)
    if 'orchestration_info' in data:
        print('   -', ', '.join(data['orchestration_info']['servers_used']))
        print('   - Primární server:', data['orchestration_info']['primary_server'])
    else:
        print('   - Neznámý')
except:
    print('   - Chyba při parsování')
"
        
        echo ""
        echo "🛠️ Použitý nástroj:"
        echo "$response" | python3 -c "
import sys, json
try:
    data = json.load(sys.stdin)
    if 'metadata' in data and 'server_details' in data['metadata']:
        for detail in data['metadata']['server_details']:
            if 'tool_description' in detail:
                tool_desc = detail['tool_description'].strip().replace('\n', ' ')[:100]
                print('   -', tool_desc + '...' if len(tool_desc) > 100 else tool_desc)
    else:
        print('   - Neznámý')
except:
    print('   - Chyba při parsování')
"
        
        echo ""
        echo "📊 Výsledek (první 300 znaků):"
        echo "$response" | python3 -c "
import sys, json
try:
    data = json.load(sys.stdin)
    if 'response' in data:
        result = data['response'][:300]
        print('   ', result + '...' if len(data['response']) > 300 else result)
    else:
        print('   Žádný výsledek')
except:
    print('   Chyba při parsování výsledku')
"
        
        # Uložení do logu
        echo "$(date): $title - SUCCESS" >> "$API_LOG"
        
    else
        echo "❌ Chyba při odesílání dotazu"
        echo "$(date): $title - ERROR" >> "$API_LOG"
    fi
    
    echo ""
    echo "-------------------------------------------"
    echo ""
}

# Kontrola, zda Gateway běží
echo "🔍 Kontroluji dostupnost MCP Gateway..."
if ! curl -s "http://localhost:8090/" > /dev/null; then
    echo "❌ MCP Gateway není dostupný na portu 8090!"
    echo "   Spusťte gateway pomocí: python gateway.py"
    exit 1
fi

echo "✅ MCP Gateway je dostupný!"
echo ""

# Testování dotazů na DWH (Data Warehouse) kolekci - CTR dohledávky
# Poznámka: Používáme prefer_servers pro správné směrování na Qdrant server

query_api "1. Informace o DWH kolekci" "Informace o kolekci dwh" "\"prefer_servers\": [\"qdrant_server\"]"

query_api "2. Detaily DWH kolekce" "Detaily kolekce dwh" "\"prefer_servers\": [\"qdrant_server\"]"

query_api "3. Seznam všech kolekcí" "Jaké kolekce máme v databázi?" "\"prefer_servers\": [\"qdrant_server\"]"

query_api "4. DWH - textové vyhledávání 1" "dohledávky CTR v kolekci dwh" "\"prefer_servers\": [\"qdrant_server\"]"

query_api "5. DWH - textové vyhledávání 2" "Single Unit report v dwh" "\"prefer_servers\": [\"qdrant_server\"]"

query_api "6. DWH - textové vyhledávání 3" "Report Unit by Process v dwh kolekci" "\"prefer_servers\": [\"qdrant_server\"]"

query_api "7. DWH - textové vyhledávání 4" "Component report v dwh" "\"prefer_servers\": [\"qdrant_server\"]"

query_api "8. DWH - textové vyhledávání 5" "Measurement report CTR v dwh" "\"prefer_servers\": [\"qdrant_server\"]"

query_api "9. DWH - textové vyhledávání 6" "dohledávky expedic v dwh kolekci" "\"prefer_servers\": [\"qdrant_server\"]"

query_api "10. DWH - textové vyhledávání 7" "PSQ QMS dohledávky v dwh" "\"prefer_servers\": [\"qdrant_server\"]"

query_api "11. DWH - textové vyhledávání 8" "atributivní chyby v dwh kolekci" "\"prefer_servers\": [\"qdrant_server\"]"

query_api "12. DWH - textové vyhledávání 9" "jednobodová lekce dohledávky v dwh" "\"prefer_servers\": [\"qdrant_server\"]"

query_api "13. DWH - textové vyhledávání 10" "Delivery report v dwh kolekci" "\"prefer_servers\": [\"qdrant_server\"]"

query_api "14. DWH - textové vyhledávání 11" "souvislosti chyb komponent v dwh" "\"prefer_servers\": [\"qdrant_server\"]"

query_api "15. DWH - test bez specifikace serveru" "informace o dwh"

print_section "SHRNUTÍ CTR DWH TESTŮ"
echo "🎯 Všechny CTR DWH testy dokončeny!"
echo "📊 Testovali jsme kolekci 'dwh' s dotazy na Core Trace Reporting:"
echo "   - Přehled CTR reportů (Single Unit, Unit by Process, Component, atd.)"
echo "   - Dohledávky sériových čísel a komponent"
echo "   - Řešení nefungujících dohledávek expedic"
echo "   - Measurement reporty a atributivní chyby"
echo "   - PSQ QMS postupy a jednobodové lekce"
echo "   - Souvislosti mezi chybami a komponentami"
echo "📁 Logy uloženy v: $API_LOG"
echo "🔍 Pro detailní analýzu použijte:"
echo "   tail -f logs/gateway.log"
echo ""

echo "$(date): CTR DWH API testy dokončeny" >> "$API_LOG"
