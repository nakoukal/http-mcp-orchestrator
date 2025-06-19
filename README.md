# DWH Assistant - Data Warehouse Assistant

Intelligent assistant for data warehouse (DWH) queries with **HTTP-only MCP protocol** integration, fully containerized with Docker support.

## 🏗️ Simplified HTTP-Only Architecture

```
Client → DWH Assistant (AI Orchestrator) → HTTP → MCP Qdrant Server → Qdrant DB
                    ↓
                HTTP → Future MCP Servers (MySQL/File/HTTP)
```

**Components:**
- **DWH Assistant (`gateway.py`)**: AI orchestrator with intelligent server selection
- **MCP Qdrant Server (`qdrant_server_http.py`)**: Standalone HTTP MCP server for vector search  
- **HTTP Communication**: Pure HTTP/REST API communication (no stdio/subprocess)
- **Containerized**: All components run as independent Docker containers
- **OpenWebUI Integration**: Custom pipe for seamless chat interface

## 🐳 Docker Deployment (Production Ready)

The DWH Assistant uses simplified HTTP-only architecture - no subprocess dependencies.

### Quick Start

```bash
# Build and run all containers
./scripts/build_containers.sh
./scripts/run_containers.sh

# Stop containers
./scripts/stop_containers.sh
```

### Manual Container Setup

#### 1. Sestavení kontejneru

```bash
# Sestavení DWH Assistant kontejneru
docker build -t dwh-assistant:latest .

# Ověření sestavení
docker images | grep dwh-assistant
```

#### 2. Vytvoření Docker sítě

```bash
# Vytvoření sítě pro komunikaci mezi kontejnery
docker network create mynet

# Ověření sítě
docker network ls | grep mynet
```

#### 3. Spuštění kontejnerů

```bash
# Spuštění DWH Assistant kontejneru
docker run -d \
  --name dwh-assistant \
  --network mynet \
  -p 8090:8090 \
  --env-file .env \
  --restart unless-stopped \
  dwh-assistant:latest

# Ověření běhu kontejneru
docker ps | grep dwh-assistant
```

#### 4. Kontrola logů a zdraví

```bash
# Zobrazení logů
docker logs dwh-assistant

# Kontrola health endpointu
curl http://localhost:8090/health

# Interaktivní vstup do kontejneru (debugging)
docker exec -it dwh-assistant /bin/bash
```

#### 5. Testování API

```bash
# Test základního endpointu
curl -X POST http://localhost:8090/query \
  -H "Content-Type: application/json" \
  -d '{
    "query": "Jaké máme data o prodejích?",
    "collection_name": "dwh"
  }'
```

### Container Configuration

**Environment Variables (.env):**
```bash
# AI Configuration
OPENAI_API_KEY=sk-ai-gateway-prod-xxx
OPENAI_MODEL_NAME=anthropic.claude-3-5-sonnet-20240620-v1:0
OPENAI_BASE_URL=https://ai-gateway.vitesco.io/v1
EMBEDDING_MODEL=cohere.embed-multilingual-v3

# Qdrant Configuration (HTTP endpoints for containers)
QDRANT_URL=http://qdrant:6333
QDRANT_API_KEY=your_qdrant_api_key
QDRANT_COLLECTION_NAME=dwh
QDRANT_MCP_URL=http://qdrant-mcp-server:8000/mcp/

# Container Configuration
PORT=8090
DISABLE_HOSTNAME_CONVERSION=true

# Debug Configuration
DEBUG_MODE=true
INCLUDE_RAW_DATA=false
```

**⚠️ Důležité:** Pro kontejnery používejte **Docker hostnames** a **interní porty** (např. `qdrant-mcp-server:8000`), ne localhost nebo host porty.

### Troubleshooting

#### Kontejner se nespustí
```bash
# Kontrola logů pro chyby
docker logs dwh-assistant

# Kontrola portů
netstat -tulpn | grep 8090

# Kontrola sítě
docker network inspect mynet
```

#### Komunikace mezi kontejnery nefunguje
```bash
# Test konektivity mezi kontejnery
docker exec dwh-assistant ping qdrant-mcp-server

# Kontrola DNS resolving
docker exec dwh-assistant nslookup qdrant-mcp-server

# DŮLEŽITÉ: Ověřte použití správných portů
# ✅ Správně: qdrant-mcp-server:8000 (interní port kontejneru)
# ❌ Špatně: qdrant-mcp-server:8083 (host port mapping)
```

#### API neodpovídá
```bash
# Kontrola health endpointu
curl -v http://localhost:8090/health

# Test s jednoduchým query
curl -X POST http://localhost:8090/query \
  -H "Content-Type: application/json" \
  -d '{"query": "test"}'
```

### Container Network Architecture

```bash
# Create Docker network
docker network create mynet

# Container communication (HTTP only):
# dwh-assistant:8090 → qdrant-mcp-server:8000 (HTTP MCP, interní port)
# qdrant-mcp-server:8000 → qdrant:6333 (Qdrant API)
```

**Síťová architektura:**
- **dwh-assistant**: Port 8090, exponovaný na host
- **qdrant-mcp-server**: Port 8000 (interní), 8083 (host mapping)
- **qdrant**: Port 6333, databáze
- **Síť**: `mynet` pro inter-container komunikaci

### Integration with OpenWebUI

When using with OpenWebUI:
- **OpenWebUI**: Run in host mode (`--net=host`) 
- **DWH Assistant**: Run in Docker network, exposed on `localhost:8090`
- **Communication**: OpenWebUI connects to `http://localhost:8090`

## 🚀 Features

### DWH Assistant - HTTP-Only Architecture ✅
- ✅ **HTTP-only MCP communication** - no subprocess dependencies
- ✅ **Intelligent AI orchestrator** with automatic server selection
- ✅ **Vector search** in Qdrant database via HTTP MCP server
- ✅ **Embedding generation** (Cohere multilingual-v3) with fallback
- ✅ **Production containerized** with proper networking
- ✅ **Clean response composition** (no technical metadata in user responses)
- ✅ **OpenWebUI integration** via custom pipe
- 🔄 MySQL forms for query submission (planned)
- 🔄 Redmine API for task creation (planned)
- 🔄 SMTP notifications for completed tasks (planned)

### HTTP MCP Server Architecture  
- ✅ **Standalone `qdrant_server_http.py`**: Pure HTTP MCP server (no stdio dependencies)
- ✅ **4 core operations**: `search_vectors`, `search_text`, `list_collections`, `get_collection_info`
- ✅ **REST API endpoints**: `/mcp/call_tool`, `/collections`, `/search`, `/health`
- ✅ **Container-ready**: Direct Qdrant integration, port 8000 (internal)
- ✅ **MCP compliance**: Standard tool call interface via HTTP

### OpenWebUI Integration
- ✅ **Custom pipe** for seamless chat integration
- ✅ **Automatic DWH Assistant** orchestrator communication
- ✅ **Czech language responses** with Markdown formatting
- ✅ **Configurable debug** and production modes
- ✅ **Host-mode compatibility** with containerized backend
- 📋 See [OPENWEBUI_INTEGRATION.md](OPENWEBUI_INTEGRATION.md) for setup details

## 📦 Project Structure

```
dwh-assistant/
├── gateway.py                 # Main AI orchestrator
├── openwebui_fnc.py          # OpenWebUI pipe integration
├── config.yaml               # System prompts and configuration
├── requirements.txt          # Python dependencies
├── Dockerfile               # Container configuration
├── .env                     # Production environment (Docker)
├── .env.local              # Local development environment
├── run_local.sh            # Local development script
├── servers/
│   └── qdrant_server_http.py # HTTP MCP server for Qdrant (standalone)
├── scripts/
│   ├── build_containers.sh # Docker build script
│   ├── run_containers.sh   # Docker run script
│   └── stop_containers.sh  # Docker stop script
├── tests/                  # Unit tests and integration tests
│   ├── test_openwebui_pipe.py  # OpenWebUI pipe integration test
│   └── test_single_pipe.py     # Quick single pipe test
└── tools/                  # Utility tools
```

### Key Files
- **`gateway.py`**: Intelligent MCP orchestrator with dual AI agents (HTTP-only communication)
- **`openwebui_fnc.py`**: OpenWebUI pipe for chat interface
- **`servers/qdrant_server_http.py`**: Standalone HTTP MCP server for Qdrant
- **`Dockerfile`**: Production-ready container configuration
- **`.env` vs `.env.local`**: Environment separation for Docker vs local development

## 🔧 Local Development

### Prerequisites
```bash
# Create virtual environment
python -m venv myenv
source myenv/bin/activate

# Install dependencies  
pip install -r requirements.txt
```

### Local Configuration
Create `.env.local` for local development:
```bash
# AI Configuration
OPENAI_API_KEY=your_openai_api_key
OPENAI_BASE_URL=https://ai-gateway.vitesco.io/v1
OPENAI_MODEL_NAME=anthropic.claude-3-5-sonnet-20240620-v1:0
EMBEDDING_MODEL=cohere.embed-multilingual-v3

# Qdrant Configuration (localhost for local development)
QDRANT_URL=http://localhost:6333
QDRANT_API_KEY=your_qdrant_key
QDRANT_COLLECTION_NAME=dwh
QDRANT_MCP_URL=http://localhost:8000/mcp/

# Debug Configuration
DEBUG_MODE=true
INCLUDE_RAW_DATA=false
```

### Run Locally
```bash
# Run local development server on port 8091
./run_local.sh

# Or manually:
python gateway.py
```

Local server runs on `http://localhost:8091` (different from Docker port to avoid conflicts).

### Testing
```bash
# Test OpenWebUI pipe integration
python tests/test_openwebui_pipe.py

# Test single pipe quickly
python tests/test_single_pipe.py

# Test embedding API
curl "http://localhost:8090/test-embedding?test_text=hello%20world"

# Test basic functionality
curl -X POST http://localhost:8090/query \
  -H "Content-Type: application/json" \
  -d '{"query": "List collections in database"}'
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
  -d '{"query": "Information about qdrant-doc collection"}'
```

### Semantic search
```bash
curl -X POST http://localhost:8090/query \
  -H "Content-Type: application/json" \
  -d '{"query": "Find documents about machine learning"}'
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

## 🚀 Production Deployment

### Key Features for Production
- ✅ **Containerized Architecture**: Ready for Docker Compose/Kubernetes
- ✅ **Environment Separation**: Different configs for local vs Docker
- ✅ **Clean Response Format**: No technical metadata in user responses
- ✅ **Embedding Fallback**: Graceful degradation if embedding API fails
- ✅ **Unified Environment Variables**: Single `EMBEDDING_MODEL` configuration
- ✅ **Health Endpoints**: `/`, `/servers`, `/test-embedding` for monitoring
- ✅ **OpenWebUI Compatible**: Seamless integration with existing chat interfaces

### Integration Patterns
```yaml
# docker-compose.yml example
version: '3.8'
services:
  dwh-assistant:
    build: .
    ports:
      - "8090:8090"
    environment:
      - OPENAI_API_KEY=${OPENAI_API_KEY}
      - QDRANT_URL=http://qdrant:6333
      - QDRANT_MCP_URL=http://qdrant-mcp-server:8083/mcp/
    networks:
      - dwh-network
    depends_on:
      - qdrant
      - qdrant-mcp-server

networks:
  dwh-network:
    external: true
```

### Monitoring & Debugging
```bash
# Health check
curl http://localhost:8090/

# Embedding API test  
curl http://localhost:8090/test-embedding

# Server status
curl http://localhost:8090/servers

# Container logs
docker logs dwh-assistant --tail 50 -f
```

## 🔧 Troubleshooting

### Common Issues

**1. Embedding API Connection Error**
```bash
# Problem: "Connection error" when generating embeddings
# Solution: Remove quotes from environment variables in .env

# ❌ Wrong (with quotes):
OPENAI_API_KEY='sk-ai-gateway-prod-xxx'
EMBEDDING_MODEL='cohere.embed-multilingual-v3'

# ✅ Correct (without quotes):
OPENAI_API_KEY=sk-ai-gateway-prod-xxx
EMBEDDING_MODEL=cohere.embed-multilingual-v3
```

**2. Container Network Issues**
```bash
# Problem: Cannot connect to Qdrant from container
# Solution: Use container hostnames, not localhost

# ❌ Wrong (localhost):
QDRANT_URL=http://localhost:6333

# ✅ Correct (container hostname):
QDRANT_URL=http://qdrant:6333
```

**3. OpenWebUI Integration**
```bash
# Problem: OpenWebUI cannot reach DWH Assistant
# Solution: Check network configuration

# OpenWebUI should run in host mode:
docker run --net=host openwebui/open-webui

# DWH Assistant should expose port 8090:
docker run -p 8090:8090 dwh-assistant
```

**4. Permission Denied (Logs)**
```bash
# Problem: Container cannot write to logs directory
# Solution: Ensure proper permissions or remove volume mount

# Option 1: Fix permissions
chmod 755 logs/

# Option 2: Run without volume mount (logs inside container)
docker run --name dwh-assistant dwh-assistant:latest  # no -v logs
```

### Debug Mode
```bash
# Enable debug mode in .env
DEBUG_MODE=true
INCLUDE_RAW_DATA=true

# Check detailed logs
docker logs dwh-assistant -f
```

---

*MCP Gateway implements full Model Context Protocol standard for maximum compatibility and extensibility.*

### Užitečné příkazy pro správu kontejnerů

#### Základní správa
```bash
# Zobrazit běžící kontejnery
docker ps

# Zobrazit všechny kontejnery (včetně zastavených)
docker ps -a

# Zastavit kontejner
docker stop dwh-assistant

# Znovu spustit kontejner
docker start dwh-assistant

# Restart kontejneru
docker restart dwh-assistant

# Smazat kontejner
docker rm dwh-assistant

# Smazat image
docker rmi dwh-assistant:latest
```

#### Monitoring a debugging
```bash
# Sledovat logy v reálném čase
docker logs -f dwh-assistant

# Zobrazit posledních 100 řádků logů
docker logs --tail 100 dwh-assistant

# Statistiky využití zdrojů
docker stats dwh-assistant

# Informace o kontejneru
docker inspect dwh-assistant

# Spustit shell v běžícím kontejneru
docker exec -it dwh-assistant /bin/bash
```

#### Čištění a údržba
```bash
# Smazat nepoužívané kontejnery
docker container prune

# Smazat nepoužívané images
docker image prune

# Smazat nepoužívané sítě
docker network prune

# Kompletní cleanup
docker system prune -a
```
