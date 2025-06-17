# DWH Assistant - Asistent pro Datový Sklad

Inteligentní asistent pro dohledávky v datovém skladu (DWH) s integrací MCP protokolu, Redmine API, SMTP a MySQL databáze.

## 🏗️ Architektura DWH Assistanta

```
Client → DWH Assistant (AI Agent) → MCP Qdrant Server → Qdrant DB
                    ↓
                MySQL/Redmine/SMTP
```

**Komponenty:**
- **DWH Assistant (`gateway.py`)**: Hlavní AI asistent pro zpracování dotazů
- **MCP Qdrant Server**: Externí MCP server pro vektorové vyhledávání
- **Databázové integrace**: MySQL, Redmine API, SMTP pro pokročilé funkce
- **Komunikace**: MCP protokol přes HTTP endpoint

## 🚀 Funkce

### DWH Assistant
- ✅ Vektorové vyhledávání v Qdrant databázi přes MCP protokol
- ✅ Lokální generování embeddings (Cohere multilingual-v3)
- ✅ Inteligentní zpracování dotazů v češtině
- ✅ Integrace s externím MCP Qdrant serverem
- 🔄 MySQL formuláře pro zadávání dohledávek
- 🔄 Redmine API pro vytváření úkolů
- 🔄 SMTP notifikace pro dokončené úkoly
- ✅ Strukturované orchestration metadata
- ✅ Fallback heuristiky pro offline použití

### Qdrant MCP Server  
- ✅ 4 MCP tools: `search_vectors`, `search_text`, `list_collections`, `get_collection_info`
- ✅ 1 MCP resource: `collections_resource` 
- ✅ 3 MCP prompts: `vector_search_prompt`, `collection_analysis_prompt`, `qdrant_help_prompt`
- ✅ Plná MCP compliance bez embedded AI agenta

## 📦 Soubory

### Hlavní komponenty
- `gateway.py` - Inteligentní MCP orchestrátor (hlavní gateway)
- `servers/qdrant_server.py` - Čistý Qdrant MCP server

### Deprecated/Reference
- `gateway_deprecated.py` - Starý gateway (pro referenci)
- `servers/qdrant_server_old_backup.py` - Původní server s embedded agentem

### Testy a nástroje
- `test_intelligent_orchestrator.sh` - Komplexní test orchestrátoru
- `test_qdrant_connection.sh` - Test Qdrant připojení

## 🔧 Spuštění

### 1. Prostředí
```bash
# Vytvoření virtual environment
python -m venv myenv
source myenv/bin/activate

# Instalace závislostí  
pip install -r requirements.txt
```

### 2. Konfigurace
Vytvořte `.env` soubor:
```bash
OPENAI_API_KEY=your_openai_api_key
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL_NAME=gpt-4

QDRANT_URL=http://localhost:6333
QDRANT_API_KEY=your_qdrant_key
```

### 3. Spuštění Gateway
```bash
# Spuštění inteligentního orchestrátoru
python gateway.py
```

Gateway běží na `http://localhost:8090`

### 4. Testování
```bash
# Komplexní test
bash test_intelligent_orchestrator.sh

# Test Qdrant připojení
bash test_qdrant_connection.sh
```

## 📡 API Endpoints

### Základní informace
```bash
GET http://localhost:8090/
```

### Seznam serverů
```bash  
GET http://localhost:8090/servers
```

### Připojení k serveru
```bash
POST http://localhost:8090/connect/{server_id}
```

### Inteligentní dotaz
```bash
POST http://localhost:8090/query
Content-Type: application/json

{
  "text": "Jaké kolekce máme v databázi?",
  "context": {"domain": "data_warehouse"},
  "prefer_servers": ["qdrant_server"]  // volitelné
}
```

## 🔍 Příklady dotazů

### Seznam kolekcí
```bash
curl -X POST http://localhost:8090/query \
  -H "Content-Type: application/json" \
  -d '{"text": "Seznam kolekcí v databázi"}'
```

### Informace o kolekci
```bash  
curl -X POST http://localhost:8090/query \
  -H "Content-Type: application/json" \
  -d '{"text": "Informace o kolekci qdrant-doc"}'
```

### Sémantické vyhledávání
```bash
curl -X POST http://localhost:8090/query \
  -H "Content-Type: application/json" \
  -d '{"text": "Najdi dokumenty o machine learning"}'
```

## 🏗️ Rozšíření

Pro přidání nového MCP serveru:

1. **Vytvořte MCP server** implementující MCP standard
2. **Přidejte konfiguraci** do `gateway.py` v `server_configs`  
3. **Aktualizujte logiku** výběru v `analyze_query_and_select_servers()`

## 📊 Monitoring

Gateway poskytuje orchestration metadata:
```json
{
  "success": true,
  "response": "...",
  "orchestration_info": {
    "servers_used": ["qdrant_server"],
    "primary_server": "qdrant_server", 
    "total_servers_called": 1,
    "successful_calls": 1,
    "errors": null
  },
  "metadata": {
    "query": "...",
    "server_details": [...]
  }
}
```

## 🚀 Produkční použití

Architektura je připravena pro:
- ✅ Škálování na více MCP serverů
- ✅ Intelligent routing a load balancing
- ✅ Monitoring a debugging s metadata
- ✅ AI-enhanced query processing

---

*MCP Gateway implementuje plný Model Context Protocol standard pro maximální kompatibilitu a rozšiřitelnost.*
