#!/bin/bash
# Skript pro spuštění gateway s jednou session a provedení manuálních testů

# Zpracování argumentů příkazové řádky
USE_REAL_MODE=false
while [[ $# -gt 0 ]]; do
  key="$1"
  case $key in
    --real)
      USE_REAL_MODE=true
      shift
      ;;
    *)
      echo "Neznámý argument: $key"
      echo "Použití: $0 [--real]"
      echo "  --real    Použije reálné spojení místo simulovaného režimu"
      exit 1
      ;;
  esac
done

echo "Spouštím MCP Gateway (Single Session) a provádím manuální testy..."
echo "Režim: $([ "$USE_REAL_MODE" == "true" ] && echo "REÁLNÉ SPOJENÍ" || echo "SIMULACE")"
echo "------------------------------------------------"

# Cesta k Python interpreteru ve virtuálním prostředí
PYTHON_BIN="$PWD/myenv/bin/python"

# Kontrola, zda existuje virtuální prostředí
if [ ! -f "$PYTHON_BIN" ]; then
    echo "CHYBA: Python interpret nebyl nalezen v $PYTHON_BIN"
    echo "Je virtuální prostředí vytvořené a aktivované?"
    exit 1
fi

# Spuštění gateway na pozadí
echo "Spouštím MCP Gateway na pozadí..."

# Přepneme nastavení režimu v souboru podle parametru
if [ "$USE_REAL_MODE" == "true" ]; then
    echo "Přepínám na REÁLNÝ režim v gateway.py..."
    sed -i 's/USE_REAL_CONNECTION = False/USE_REAL_CONNECTION = True/g' gateway.py
else
    echo "Přepínám na SIMULOVANÝ režim v gateway.py..."
    sed -i 's/USE_REAL_CONNECTION = True/USE_REAL_CONNECTION = False/g' gateway.py
fi

# Pokud je vybrán reálný režim, ujistíme se, že Qdrant server běží
if [ "$USE_REAL_MODE" == "true" ]; then
    # Načteme proměnné prostředí z .env souboru
    if [ -f ".env" ]; then
        echo "Načítám proměnné prostředí ze souboru .env"
        source .env
    fi
    
    echo "Spouštím Qdrant server na pozadí..."
    $PYTHON_BIN servers/qdrant_server.py --server > qdrant_server.log 2>&1 &
    QDRANT_PID=$!
    
    # Počkáme pár sekund, aby se Qdrant server stihl nastartovat
    echo "Čekám 5 sekund na nastartování Qdrant serveru..."
    sleep 5
    
    # Kontrola, zda Qdrant server běží
    if ! ps -p $QDRANT_PID > /dev/null; then
        echo "CHYBA: Qdrant server se nepodařilo spustit. Kontrolujte qdrant_server.log"
        exit 1
    fi
    
    echo "Qdrant server běží s PID: $QDRANT_PID"
fi

# Spustíme gateway
$PYTHON_BIN gateway.py &
GATEWAY_PID=$!

# Počkáme pár sekund, aby se gateway stihla nastartovat
echo "Čekám 5 sekund na nastartování gateway..."
sleep 5

# Kontrola, zda gateway běží
if ! ps -p $GATEWAY_PID > /dev/null; then
    echo "CHYBA: MCP Gateway se nepodařilo spustit."
    exit 1
fi

echo "MCP Gateway běží s PID: $GATEWAY_PID"
echo ""

# Spuštění manuálních testů
echo "Spouštím manuální testy přes HTTP API..."
echo "1. Základní informace o API:"
curl -s http://localhost:8089/ | python -m json.tool
echo ""

echo "2. Seznam dostupných serverů:"
curl -s http://localhost:8089/servers | python -m json.tool
echo ""

echo "3. Připojení k serveru qdrant_server:"
curl -s -X POST http://localhost:8089/connect/qdrant_server | python -m json.tool
echo ""

echo "4. Ověření seznamu nástrojů:"
curl -s http://localhost:8089/tools/qdrant_server | python -m json.tool
echo ""

# Testovací dotaz
echo "5. Testovací dotaz:"
curl -s -X POST -H "Content-Type: application/json" \
     -d '{"text": "Co je to vektorová databáze?", "server_id": "qdrant_server"}' \
     http://localhost:8089/query | python -m json.tool
echo ""

# Ukončení gateway
echo "Ukončuji MCP Gateway (PID: $GATEWAY_PID)..."
kill $GATEWAY_PID

echo "------------------------------------------------"
echo "Testování dokončeno."
