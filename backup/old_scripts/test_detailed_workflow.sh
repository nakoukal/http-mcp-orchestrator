#!/bin/bash
# Detailní test celého workflow embedding vyhledávání

echo "=========================================="
echo "  DETAILNÍ TEST WORKFLOW ZPRACOVÁNÍ"
echo "=========================================="

# Vytvoření logs složky
mkdir -p logs
WORKFLOW_LOG="logs/detailed_workflow.log"
echo "$(date): Start detailního workflow testu" > "$WORKFLOW_LOG"

# Test konkrétního dotazu
QUESTION="Jak najít souvislost mezi procesní chybou a komponentou v CTR?"

echo "🎯 TESTOVANÝ DOTAZ:"
echo "   '$QUESTION'"
echo ""

echo "📋 WORKFLOW ANALÝZA:"
echo "1️⃣  Dotaz → Orchestrátor (Gateway)"
echo "2️⃣  AI Agent výběr serveru (nebo prefer_servers)"
echo "3️⃣  Detekce klíčových slov pro enhanced search"
echo "4️⃣  Generování embedding vektoru"
echo "5️⃣  MCP komunikace s Qdrant serverem"
echo "6️⃣  Vektorové vyhledávání v kolekci"
echo "7️⃣  Zpracování a vrácení výsledků"
echo ""

echo "🚀 SPOUŠTĚNÍ TESTU..."
echo "$(date): Test question: $QUESTION" >> "$WORKFLOW_LOG"

# Odeslání dotazu s verbose logováním
response=$(curl -s -X POST "http://localhost:8090/query" \
    -H "Content-Type: application/json" \
    -d "{\"text\": \"$QUESTION\", \"prefer_servers\": [\"qdrant_server\"]}")

echo "Raw response:" >> "$WORKFLOW_LOG"
echo "$response" >> "$WORKFLOW_LOG"
echo "---" >> "$WORKFLOW_LOG"

echo "📊 ANALÝZA ODPOVĚDI:"

# 1. Kontrola úspěchu
success=$(echo "$response" | python3 -c "
import sys, json
try:
    data = json.load(sys.stdin)
    print('true' if data.get('success') else 'false')
except:
    print('error')
")

echo "✅ Úspěch dotazu: $success"

# 2. Použitý server
server_used=$(echo "$response" | python3 -c "
import sys, json
try:
    data = json.load(sys.stdin)
    print(data.get('orchestration_info', {}).get('primary_server', 'unknown'))
except:
    print('error')
")

echo "🔧 Primární server: $server_used"

# 3. Použitý nástroj
tool_used=$(echo "$response" | python3 -c "
import sys, json
try:
    data = json.load(sys.stdin)
    metadata = data.get('metadata', {})
    server_details = metadata.get('server_details', [])
    if server_details and len(server_details) > 0:
        tool_desc = server_details[0].get('tool_description', 'unknown')
        print(tool_desc[:60] + '...' if len(tool_desc) > 60 else tool_desc)
    else:
        print('unknown')
except:
    print('error')
")

echo "🛠️  Použitý nástroj: $tool_used"

# 4. Analýza výsledků vyhledávání
echo ""
echo "📈 VÝSLEDKY VYHLEDÁVÁNÍ:"

echo "$response" | python3 -c "
import sys, json
try:
    data = json.load(sys.stdin)
    resp = data.get('response', {})
    
    if isinstance(resp, dict) and 'results' in resp:
        total = resp.get('total_found', 0)
        threshold = resp.get('query_info', {}).get('score_threshold', 'unknown')
        collection = resp.get('collection', 'unknown')
        
        print(f'   📚 Kolekce: {collection}')
        print(f'   🎯 Score threshold: {threshold}')
        print(f'   📊 Celkem nalezeno: {total} výsledků')
        print('')
        
        if resp.get('results'):
            print('   🔍 TOP VÝSLEDKY:')
            for i, result in enumerate(resp['results'][:3]):
                score = result.get('score', 0)
                payload = result.get('payload', {})
                text = payload.get('text', '')[:150].replace('\n', ' ').replace('\r', '')
                file_name = payload.get('file_name', 'unknown')
                
                print(f'   {i+1}. Score: {score:.4f}')
                print(f'      Soubor: {file_name}')
                print(f'      Text: \"{text}...\"')
                print('')
        else:
            print('   ⚠️  Žádné výsledky nalezeny!')
    else:
        print(f'   📝 Neočekávaná struktura odpovědi: {type(resp)}')
        if isinstance(resp, str):
            print(f'   📄 Raw odpověď: {resp[:200]}...')
            
except Exception as e:
    print(f'   💥 Chyba při analýze: {e}')
"

# 5. Kontrola klíčových slov
echo ""
echo "🎯 RELEVANCE VÝSLEDKŮ:"

keywords_found=$(echo "$response" | python3 -c "
import sys, json
try:
    data = json.load(sys.stdin)
    resp = data.get('response', {})
    
    # Klíčová slova z dotazu
    keywords = ['souvislost', 'procesní', 'chyba', 'komponenta', 'CTR']
    found_keywords = []
    
    if isinstance(resp, dict) and 'results' in resp:
        all_text = ''
        for result in resp.get('results', []):
            payload = result.get('payload', {})
            text = payload.get('text', '').lower()
            all_text += ' ' + text
            
        for keyword in keywords:
            if keyword.lower() in all_text:
                found_keywords.append(keyword)
                
        print(f'Nalezená klíčová slova: {found_keywords}')
        print(f'Relevance: {len(found_keywords)}/{len(keywords)} klíčových slov')
    else:
        print('Nelze analyzovat relevanci - neočekávaná struktura')
        
except Exception as e:
    print(f'Chyba: {e}')
")

echo "   $keywords_found"

echo ""
echo "=========================================="
echo "  WORKFLOW SHRNUTÍ"
echo "=========================================="
echo "🎯 Testovaný dotaz zpracován!"
echo "📁 Detailní log: $WORKFLOW_LOG"
echo "🔧 Embedding model funguje: $([ "$success" = "true" ] && echo "✅ ANO" || echo "❌ NE")"
echo "📊 Server routing: $([ "$server_used" = "qdrant_server" ] && echo "✅ SPRÁVNÝ" || echo "⚠️  NEOČEKÁVANÝ")"
echo ""

# Uložení výsledku do logu
echo "$(date): Workflow test completed - Success: $success, Server: $server_used" >> "$WORKFLOW_LOG"
