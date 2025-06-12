#!/bin/bash
# Skript pro spuštění MCP Gateway s logováním

echo "Spouštím MCP Gateway..."
echo "====================="

# Vytvoření logs složky
mkdir -p logs

# Definice log souboru
GATEWAY_LOG="logs/gateway_production.log"

echo "$(date): Spouštění MCP Gateway v produkčním režimu" >> "$GATEWAY_LOG"

# Spuštění gateway s logováním
echo "Gateway se spouští - logy se ukládají do $GATEWAY_LOG"
echo "Pro ukončení použijte Ctrl+C"
echo ""

python gateway.py 2>&1 | tee -a "$GATEWAY_LOG"