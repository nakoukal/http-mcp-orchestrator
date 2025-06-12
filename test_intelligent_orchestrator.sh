#!/bin/bash
# Test inteligentního MCP orchestrátoru

echo "===== Test Inteligentního MCP Orchestrátoru ====="

# Vytvoření logs složky
mkdir -p logs

# Definice log souborů
GATEWAY_LOG="logs/test_gateway.log"
TEST_LOG="logs/test_orchestrator.log"

# Přesměrování výstupu do log souborů
exec > >(tee -a "$TEST_LOG") 2>&1

echo "$(date): Zahájení testu inteligentního MCP orchestrátoru" >> "$TEST_LOG"

# Funkce pro čekání na spuštění služby
wait_for_service() {
    local url=$1
    local service_name=$2
    local max_attempts=$3
    local attempt=1
    
    echo "Čekám na dostupnost služby $service_name na $url..."
    
    while [ $attempt -le $max_attempts ]; do
        if curl -s --fail "$url" > /dev/null; then
            echo "Služba $service_name je dostupná!"
            return 0
        fi
        
        echo "Pokus $attempt/$max_attempts - služba $service_name zatím není dostupná"
        sleep 3
        attempt=$((attempt + 1))
    done
    
    echo "Služba $service_name není dostupná ani po $max_attempts pokusech"
    return 1
}

# Načtení proměnných prostředí
if [ -f ".env" ]; then
    echo "Načítám proměnné prostředí ze souboru .env"
    source .env
else
    echo "Soubor .env nenalezen!"
    exit 1
fi

# Spuštění inteligentního orchestrátoru na pozadí
echo "Spouštím inteligentní orchestrátor..."
python gateway.py > orchestrator.log 2>&1 &
ORCHESTRATOR_PID=$!
echo "Orchestrátor PID: $ORCHESTRATOR_PID"

# Funkce pro úklid při ukončení
cleanup() {
    echo "Ukončuji test a uklízím..."
    if ps -p $ORCHESTRATOR_PID > /dev/null; then
        echo "Zabíjím proces orchestrátoru (PID: $ORCHESTRATOR_PID)..."
        kill $ORCHESTRATOR_PID
        wait $ORCHESTRATOR_PID 2>/dev/null
    else
        echo "Proces orchestrátoru (PID: $ORCHESTRATOR_PID) již neběží."
    fi
    echo "Test dokončen."
}
trap cleanup EXIT SIGINT SIGTERM

# Počkáme na spuštění orchestrátoru
wait_for_service "http://localhost:8090" "Orchestrátor" 15

if [ $? -ne 0 ]; then
    echo "Orchestrátor není dostupný, ukončuji test."
    exit 1
fi

echo ""
echo "===== Základní informace o Inteligentním Orchestrátoru ====="
curl -s http://localhost:8090/ | python -m json.tool
echo ""

echo "===== Seznam dostupných MCP serverů ====="
curl -s http://localhost:8090/servers | python -m json.tool
echo ""

echo "===== Připojení k Qdrant MCP serveru ====="
curl -s -X POST http://localhost:8090/connect/qdrant_server | python -m json.tool
echo ""

echo "===== Stav serverů po připojení ====="
curl -s http://localhost:8090/servers | python -m json.tool
echo ""

echo "===== Inteligentní dotaz - automatický výběr serveru ====="
QUESTION_TEXT="Co je to vektorová databáze a jaké kolekce máme k dispozici?"
curl -s -X POST -H "Content-Type: application/json" -d '{
    "text": "'"${QUESTION_TEXT}"'",
    "context": {"domain": "data_warehouse", "user_type": "analyst"}
}' http://localhost:8090/query | python -m json.tool
echo ""

echo "===== Dotaz s preferovaným serverem ====="
curl -s -X POST -H "Content-Type: application/json" -d '{
    "text": "Jaké kolekce máme v Qdrantu?",
    "prefer_servers": ["qdrant_server"]
}' http://localhost:8090/query | python -m json.tool
echo ""

echo "===== Test dokončen ====="
exit 0
