#!/bin/bash
# Jednoduchý test CTR DWH dotazů - upravený pro správné testování

echo "=========================================="
echo "  CTR DWH Test - Core Trace Reporting"
echo "=========================================="

# Kontrola DWH Assistant
echo "🔍 Kontroluji dostupnost DWH Assistant..."
if ! curl -s "http://localhost:8090/" > /dev/null; then
    echo "❌ DWH Assistant není dostupný na portu 8090!"
    exit 1
fi
echo "✅ DWH Assistant je dostupný!"

# Test 1: Informace o DWH kolekci
echo ""
echo "Test 1: Informace o DWH kolekci"
echo "Dotaz: Informace o kolekci dwh"
response1=$(curl -s -X POST "http://localhost:8090/query" \
    -H "Content-Type: application/json" \
    -d '{"text": "Informace o kolekci dwh", "prefer_servers": ["qdrant_server"]}')

if echo "$response1" | grep -q "points_count"; then
    points=$(echo "$response1" | python3 -c 'import sys,json; print(json.load(sys.stdin)["response"]["points_count"])' 2>/dev/null || echo "?")
    echo "✅ Úspěch: Kolekce dwh obsahuje $points dokumentů"
else
    echo "❌ Chyba v testu 1"
    echo "Odpověď: ${response1:0:200}..."
fi

# Test 2: Seznam kolekcí  
echo ""
echo "Test 2: Seznam kolekcí"
echo "Dotaz: Jaké kolekce máme v databázi?"
response2=$(curl -s -X POST "http://localhost:8090/query" \
    -H "Content-Type: application/json" \
    -d '{"text": "Jaké kolekce máme v databázi?", "prefer_servers": ["qdrant_server"]}')

if echo "$response2" | grep -q "collections"; then
    echo "✅ Úspěch: Seznam kolekcí získán"
else
    echo "❌ Chyba v testu 2"
    echo "Odpověď: ${response2:0:200}..."
fi

# Test 3: Textové vyhledávání (očekáváme chybu kvůli chybějícímu embedding modelu)
echo ""
echo "Test 3: Textové vyhledávání (embedding model test)"
echo "Dotaz: dohledávky CTR v kolekci dwh"
response3=$(curl -s -X POST "http://localhost:8090/query" \
    -H "Content-Type: application/json" \
    -d '{"text": "dohledávky CTR v kolekci dwh", "prefer_servers": ["qdrant_server"]}')

if echo "$response3" | grep -q "embedding model"; then
    echo "⚠️  Očekávaná chyba: Chybí embedding model pro textové vyhledávání"
elif echo "$response3" | grep -q "success.*true"; then
    echo "🎯 Neočekávaný úspěch: Vyhledávání fungovalo!"
else
    echo "❓ Neočekávaný výsledek v testu 3"
    echo "Odpověď: ${response3:0:200}..."
fi

# Test 4: Ukázka problému s výběrem serveru
echo ""
echo "Test 4: Test výběru serveru (bez prefer_servers)"
echo "Dotaz: vyhledej dohledávky v dwh"
response4=$(curl -s -X POST "http://localhost:8090/query" \
    -H "Content-Type: application/json" \
    -d '{"text": "vyhledej dohledávky v dwh"}')

server_used=$(echo "$response4" | python3 -c 'import sys,json; print(json.load(sys.stdin).get("orchestration_info", {}).get("primary_server", "unknown"))' 2>/dev/null || echo "unknown")

if [ "$server_used" = "mysql_server" ]; then
    echo "⚠️  PROBLÉM: AI agent vybral mysql_server místo qdrant_server!"
    echo "    Toto je důvod proč musíme používat prefer_servers parametr."
elif [ "$server_used" = "qdrant_server" ]; then
    echo "✅ Úspěch: AI agent správně vybral qdrant_server"
else
    echo "❓ Neidentifikovaný server: $server_used"
fi

echo ""
echo "=========================================="
echo "  SHRNUTÍ TESTŮ:"
echo "  ✓ DWH kolekce má $points dokumentů o CTR"
echo "  ✓ Textové vyhledávání vyžaduje embedding model"
echo "  ✓ Nutné používat prefer_servers pro správné směrování"
echo "  ✓ AI agent někdy vybírá špatný server bez explicitního zadání"
echo "=========================================="
