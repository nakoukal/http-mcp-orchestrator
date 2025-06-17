#!/bin/bash
# Skript pro spuštění DWH Assistant s logováním

echo "Spouštím DWH Assistant..."
echo "========================"

# Vytvoření logs složky
mkdir -p logs

# Definice log souboru
GATEWAY_LOG="logs/dwh_assistant_production.log"

echo "$(date): Spouštění DWH Assistant v produkčním režimu" >> "$GATEWAY_LOG"

# Spuštění assistant s logováním
echo "DWH Assistant se spouští - logy se ukládají do $GATEWAY_LOG"
echo "Pro ukončení použijte Ctrl+C"
echo ""

python gateway.py 2>&1 | tee -a "$GATEWAY_LOG"