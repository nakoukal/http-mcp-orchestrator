# DWH Assistant - Data Warehouse Assistant

Intelligent assistant for data warehouse (DWH) queries with MCP protocol integration, Redmine API, SMTP and MySQL database.

## 🏗️ DWH Assistant Architecture

```
Client → DWH Assistant (AI Agent) → MCP Qdrant Server → Qdrant DB
                    ↓
                MySQL/Redmine/SMTP
```

**Components:**
- **DWH Assistant (`gateway.py`)**: Main AI assistant for query processing
- **MCP Qdrant Server**: External MCP server for vector search
- **Database integrations**: MySQL, Redmine API, SMTP for advanced features
- **Communication**: MCP protocol over HTTP endpoint

## 🚀 Features

### DWH Assistant
- ✅ Vector search in Qdrant database via MCP protocol
- ✅ Local embedding generation (Cohere multilingual-v3)
- ✅ Intelligent query processing in Czech
- ✅ Integration with external MCP Qdrant server
- 🔄 MySQL forms for query submission
- 🔄 Redmine API for task creation
- 🔄 SMTP notifications for completed tasks
- ✅ Structured orchestration metadata
- ✅ Fallback heuristics for offline use

### Qdrant MCP Server  
- ✅ 4 MCP tools: `search_vectors`, `search_text`, `list_collections`, `get_collection_info`
- ✅ 1 MCP resource: `collections_resource` 
- ✅ 3 MCP prompts: `vector_search_prompt`, `collection_analysis_prompt`, `qdrant_help_prompt`
- ✅ Full MCP compliance without embedded AI agent

### OpenWebUI Integration
- ✅ Custom pipe for seamless chat integration
- ✅ Automatic DWH Assistant orchestrator communication
- ✅ Czech language responses with Markdown formatting
- ✅ Configurable debug and production modes
- 📋 See [OPENWEBUI_INTEGRATION.md](OPENWEBUI_INTEGRATION.md) for details

## 📦 Files

### Main components
- `gateway.py` - Intelligent MCP orchestrator (main gateway)
- `servers/qdrant_server.py` - Clean Qdrant MCP server
- `openwebui_fnc.py` - OpenWebUI pipe integration

### Documentation
- `OPENWEBUI_INTEGRATION.md` - Complete OpenWebUI setup guide
- `PROJECT_STRUCTURE.md` - Project organization overview

### Deprecated/Reference
- `gateway_deprecated.py` - Old gateway (for reference)
- `servers/qdrant_server_old_backup.py` - Original server with embedded agent

### Tests and tools
- `test_intelligent_orchestrator.sh` - Comprehensive orchestrator test
- `test_qdrant_connection.sh` - Qdrant connection test

## 🔧 Setup

### 1. Environment
```bash
# Create virtual environment
python -m venv myenv
source myenv/bin/activate

# Install dependencies  
pip install -r requirements.txt
```

### 2. Configuration
Create `.env` file:
```bash
# AI Configuration
OPENAI_API_KEY=your_openai_api_key
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL_NAME=gpt-4

# Qdrant Configuration
QDRANT_URL=http://localhost:6333
QDRANT_API_KEY=your_qdrant_key
QDRANT_COLLECTION_NAME=dwh

# Response Configuration
INCLUDE_RAW_DATA=false     # Production: false, Debug: true
DEBUG_MODE=false
```

### 3. Start Gateway
```bash
# Start intelligent orchestrator
python gateway.py
```

Gateway runs on `http://localhost:8090`

### 4. Testing
```bash
# Comprehensive test
bash scripts/simple_api_test.sh

# CTR specific test
bash scripts/simple_ctr_test.sh

# Run all pytest tests
bash scripts/run_tests.sh
```

## 📡 API Endpoints

### Basic information
```bash
GET http://localhost:8090/
```

### List servers
```bash  
GET http://localhost:8090/servers
```

### Connect to server
```bash
POST http://localhost:8090/connect/{server_id}
```

### Intelligent query
```bash
POST http://localhost:8090/query
Content-Type: application/json

{
  "text": "What collections do we have in the database?",
  "context": {"domain": "data_warehouse"},
  "prefer_servers": ["qdrant_server"],  // optional
  "include_raw_data": false             // optional, default from .env
}
```

**Response optimization:**
- `include_raw_data: false` (default) - Production mode: Only AI-processed response
- `include_raw_data: true` - Debug mode: Includes raw data from MCP servers
- Default value controlled by `INCLUDE_RAW_DATA` in `.env` file

## 🔍 Query Examples

### List collections
```bash
curl -X POST http://localhost:8090/query \
  -H "Content-Type: application/json" \
  -d '{"text": "List collections in database"}'
```

### Collection information
```bash  
curl -X POST http://localhost:8090/query \
  -H "Content-Type: application/json" \
  -d '{"text": "Information about qdrant-doc collection"}'
```

### Semantic search
```bash
curl -X POST http://localhost:8090/query \
  -H "Content-Type: application/json" \
  -d '{"text": "Find documents about machine learning"}'
```

## 🏗️ Extensions

To add a new MCP server:

1. **Create MCP server** implementing MCP standard
2. **Add configuration** to `gateway.py` in `server_configs`  
3. **Update logic** selection in `analyze_query_and_select_servers()`

## 📊 Monitoring

Gateway provides orchestration metadata:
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

## 🚀 Production Use

Architecture is ready for:
- ✅ Scaling to multiple MCP servers
- ✅ Intelligent routing and load balancing
- ✅ Monitoring and debugging with metadata
- ✅ AI-enhanced query processing

---

*MCP Gateway implements full Model Context Protocol standard for maximum compatibility and extensibility.*
