#!/bin/bash
# Skript pro spuštění DWH Assistant a provedení manuálních testů

echo "Spouštím DWH Assistant a provádím manuální testy..."
echo "--------------------------------------------------"

# Cesta k Python interpreteru ve virtuálním prostředí
PYTHON_BIN="$PWD/myenv/bin/python"

# Kontrola, zda existuje virtuální prostředí
if [ ! -f "$PYTHON_BIN" ]; then
    echo "CHYBA: Python interpret nebyl nalezen v $PYTHON_BIN"
    echo "Je virtuální prostředí vytvořené a aktivované?"
    exit 1
fi

# Spuštění DWH Assistant na pozadí
echo "Spouštím DWH Assistant na pozadí..."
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
$PYTHON_BIN tests/http_test_gateway.py

# Ukončení gateway
echo ""
echo "Ukončuji MCP Gateway (PID: $GATEWAY_PID)..."
kill $GATEWAY_PID

echo "------------------------------------------------"
echo "Testování dokončeno."
