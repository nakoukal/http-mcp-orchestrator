#!/bin/bash
# Skript pro testování reálného spojení s Qdrant serverem přes Gateway

echo "===== Test reálného spojení s Qdrant serverem přes Gateway ====="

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
        sleep 3 # Zvýšený interval pro případ pomalejšího startu
        attempt=$((attempt + 1))
    done
    
    echo "Služba $service_name není dostupná ani po $max_attempts pokusech"
    return 1
}

# Nastavení proměnných prostředí
# Použijeme existující soubor .env
if [ -f ".env" ]; then
    echo "Načítám proměnné prostředí ze souboru .env"
    source .env
else
    echo "Soubor .env nenalezen, používám výchozí hodnoty (může selhat, pokud chybí skutečné klíče)"
    export OPENAI_API_KEY="${OPENAI_API_KEY:-sk-demo-key}"
    export OPENAI_BASE_URL="${OPENAI_BASE_URL:-https://api.openai.com/v1}"
    export OPENAI_MODEL_NAME="${OPENAI_MODEL_NAME:-gpt-4o}"
    export EMBEDDING_API_MODEL="${EMBEDDING_API_MODEL:-text-embedding-3-large}"
    export QDRANT_URL="${QDRANT_URL:-http://localhost:6333}" # Použito Qdrant serverem, ne přímo zde
    export QDRANT_API_KEY="${QDRANT_API_KEY}"
    export DEBUG_MODE="${DEBUG_MODE:-true}"
fi

# Spuštění gateway na pozadí
echo "Spouštím gateway.py..."
python gateway.py > gateway.log 2>&1 &
GATEWAY_PID=$!
echo "Gateway PID: $GATEWAY_PID"

# Funkce pro úklid při ukončení skriptu
cleanup() {
    echo "Ukončuji test a uklízím..."
    if ps -p $GATEWAY_PID > /dev/null; then
        echo "Zabíjím proces gateway (PID: $GATEWAY_PID)..."
        kill $GATEWAY_PID
        wait $GATEWAY_PID 2>/dev/null # Počkáme na ukončení
    else
        echo "Proces gateway (PID: $GATEWAY_PID) již neběží."
    fi
    echo "Test dokončen."
}
trap cleanup EXIT SIGINT SIGTERM

# Počkáme na spuštění gateway
wait_for_service "http://localhost:8089" "Gateway" 15 # Zvýšený počet pokusů

if [ $? -ne 0 ]; then
    echo "Gateway není dostupná, ukončuji test."
    exit 1 # Cleanup se zavolá automaticky díky trap
fi

echo ""
echo "===== Základní informace o API Gateway ====="
curl -s http://localhost:8089/
echo ""
echo ""

echo "===== Seznam dostupných serverů (konfigurovaných v Gateway) ====="
curl -s http://localhost:8089/servers | python -m json.tool
echo ""

echo "===== Připojení k Qdrant MCP serveru přes Gateway ====="
echo "Tento krok by měl v Gateway spustit qdrant_server.py jako MCP proces."
curl -s -X POST http://localhost:8089/connect/qdrant_server | python -m json.tool
echo ""

# Krátká pauza, aby se MCP server stihl plně inicializovat po spuštění přes gateway
echo "Čekám 5 sekund, aby se Qdrant MCP server stihl plně inicializovat..."
sleep 5

echo "===== Seznam nástrojů Qdrant MCP serveru (přes Gateway) ====="
curl -s http://localhost:8089/tools/qdrant_server | python -m json.tool
echo ""

echo "===== Dotaz na Qdrant MCP server (nástroj 'process_query') přes Gateway ====="
QUESTION_TEXT="Co je to vektorová databáze a k čemu se používá?"
curl -s -X POST -H "Content-Type: application/json" -d '{
    "text": "'"${QUESTION_TEXT}"'",
    "server_id": "qdrant_server",
    "tool_name": "process_query",
    "tool_params": {
        "question": "'"${QUESTION_TEXT}"'"
    }
}' http://localhost:8089/query | python -m json.tool
echo ""

echo "===== Testovací sekvence dokončena, úklid proběhne automaticky. ====="
# Explicitní exit 0 pro úspěšné dokončení, pokud sem skript dojde
exit 0
