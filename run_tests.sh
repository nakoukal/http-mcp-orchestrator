#!/bin/bash
# Skript pro spuštění všech testů

echo "Spouštím testy pro MCP Gateway a servery..."
echo "-------------------------------------------"

# Kontrola, zda je nainstalován pytest
if ! command -v pytest &> /dev/null; then
    echo "CHYBA: pytest není nainstalován. Nainstalujte ho pomocí: pip install pytest pytest-asyncio"
    exit 1
fi

# Spuštění testů
pytest -xvs tests/

echo "-------------------------------------------"
echo "Všechny testy dokončeny."
