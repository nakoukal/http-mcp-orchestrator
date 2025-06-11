# MCP Server Gateway

Centralizovaná API brána pro přístup k různým MCP serverům pro vektorové vyhledávání a práci s jazykovými modely.

## Popis projektu

Tento projekt poskytuje jednotné REST API rozhraní pro přístup k serverům implementujícím Model Context Protocol (MCP). Podporuje dynamické spouštění serverů na vyžádání a poskytuje standardizované rozhraní pro dotazování.

## Architektura

```
┌───────────────┐     ┌────────────────┐     ┌────────────────┐
│               │     │                │     │                │
│  FastAPI      │     │  MCP Gateway   │     │  Qdrant Server │
│  Endpoint     │────▶│  (Orchestrátor)│────▶│                │
│               │     │                │     │                │
└───────────────┘     └────────┬───────┘     └────────────────┘
                               │
                               │             ┌────────────────┐
                               │             │                │
                               └────────────▶│  Další servery │
                                             │  (Budoucí)     │
                                             │                │
                                             └────────────────┘
```

## Instalace

1. Naklonujte repozitář:
   ```bash
   git clone https://github.com/yourusername/mcp-server.git
   cd mcp-server
   ```

2. Vytvořte a aktivujte virtuální prostředí:
   ```bash
   python -m venv myenv
   source myenv/bin/activate  # Na Windows: myenv\Scripts\activate
   ```

3. Nainstalujte závislosti:
   ```bash
   pip install -r requirements.txt
   ```

4. Nastavte proměnné prostředí:
   ```bash
   cp config/env.template .env
   # Upravte .env podle vašich potřeb
   ```

## Použití

### Spuštění API brány

```bash
python gateway.py
```

Gateway bude dostupná na adrese http://localhost:8084/docs

### Dostupné endpointy

- `GET /servers` - Seznam dostupných MCP serverů
- `GET /tools/{server_id}` - Seznam nástrojů pro konkrétní server
- `POST /query` - Dotaz na MCP server

## Přidání nového serveru

1. Vytvořte nový soubor v adresáři `servers` (např. `servers/new_server.py`)
2. Implementujte server pomocí FastMCP
3. Přidejte konfiguraci serveru do slovníku `MCP_SERVERS` v souboru `gateway.py`

## Licence

MIT License

## Autoři

Váš tým / organizace