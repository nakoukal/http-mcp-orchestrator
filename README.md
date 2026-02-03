# DWH Assistant - Data Warehouse Assistant

Intelligent assistant for data warehouse (DWH) queries with **HTTP-only MCP protocol** integration, fully containerized with Docker support.

## 🤖 Multi-LLM Provider Support

DWH Assistant now supports multiple LLM providers! Switch between OpenAI, Ollama (local), and other providers using environment variables.

**📖 See [LLM_PROVIDERS.md](LLM_PROVIDERS.md) for detailed configuration guide.**

Quick examples:
- **OpenAI**: `LLM_PROVIDER=openai OPENAI_API_KEY=sk-... ./scripts/run_containers.sh`
- **Ollama (Local)**: `LLM_PROVIDER=ollama OLLAMA_MODEL=llama2:7b ./scripts/run_containers.sh`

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

#### 1. Build container

```bash
# Build DWH Assistant container
docker build -t dwh-assistant:latest .

# Verify build
docker images | grep dwh-assistant
```

#### 2. Create Docker networnk

```bash
# Create network for inter-container communication
docker network create mynet

# Verify network
docker network ls | grep mynet
```

#### 3. Start containers

```bash
# Start DWH Assistant container
docker run -d \
  --name dwh-assistant \
  --network mynet \
  -p 8090:8090 \
  --env-file .env \
  --restart unless-stopped \
  dwh-assistant:latest

# Verify container is running
docker ps | grep dwh-assistant
```

#### 4. Check logs and health

```bash
# View logs
docker logs dwh-assistant

# Check health endpoint
curl http://localhost:8090/health

# Interactive access to container (debugging)
docker exec -it dwh-assistant /bin/bash
```

#### 5. Test API

```bash
# Test basic endpoint
curl -X POST http://localhost:8090/query \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What data do we have about sales?",
    "collection_name": "dwh"
  }'
```

### Container Configuration

**Environment Variables (.env):**
```bash
# ======================
# LLM Provider Configuration
# ======================

# LLM Provider: 'openai' or 'ollama'
LLM_PROVIDER=openai

# OpenAI Configuration (when LLM_PROVIDER=openai)
OPENAI_API_KEY=sk-ai-gateway-prod-xxx
OPENAI_MODEL=anthropic.claude-3-5-sonnet-20240620-v1:0
OPENAI_BASE_URL=https://ai-gateway.vitesco.io/v1

# Ollama Configuration (when LLM_PROVIDER=ollama)
OLLAMA_BASE_URL=http://localhost:11434/v1
OLLAMA_MODEL=llama2:7b
# OLLAMA_API_KEY=  # Optional - Ollama usually doesn't require API key

# AI Response Settings
MAX_TOKENS=2000
TEMPERATURE=0.7

# ======================
# Application Configuration
# ======================

# FastAPI Server Configuration (for container deployment)
HOST=0.0.0.0
PORT=8090
BASE_URL_PREFIX=/dwh-assistant

# MCP Server Configuration (Docker hostnames)
QDRANT_MCP_URL=http://qdrant-mcp-server:8000/mcp/
DISABLE_HOSTNAME_CONVERSION=true
QDRANT_COLLECTION_NAME=dwh

# Debug Configuration
DEBUG_MODE=true
INCLUDE_RAW_DATA=false

# System Configuration
PYTHON_PATH=/path/to/python/environment

# Future integrations (not yet implemented)
# MySQL_HOST=localhost
# MySQL_PORT=3306
# MySQL_DB=dwh_forms
# REDMINE_URL=https://redmine.example.com
# SMTP_HOST=smtp.example.com
```

### LLM Provider Setup

#### Using OpenAI (Default)
```bash
# Set environment variables
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-your-api-key
OPENAI_MODEL=gpt-4
OPENAI_BASE_URL=https://api.openai.com/v1
```

#### Using Ollama (Local LLM)
```bash
# Install and start Ollama locally
curl -fsSL https://ollama.ai/install.sh | sh
ollama serve
ollama pull llama2:7b  # or other model

# Set environment variables
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434/v1
OLLAMA_MODEL=llama2:7b
```

#### Using Ollama in Docker Network
```bash
# Run Ollama container
docker run -d --name ollama \
  --network dwh-assistant-network \
  -p 11434:11434 \
  ollama/ollama

# Pull model inside container
docker exec ollama ollama pull llama2:7b

# Configure DWH Assistant to use containerized Ollama
OLLAMA_BASE_URL=http://ollama:11434/v1
```

**⚠️ Important:** For containers use **Docker hostnames** and **internal ports** (e.g. `qdrant-mcp-server:8000`), not localhost or host ports.

### Troubleshooting

#### Container won't start
```bash
# Check logs for errors
docker logs dwh-assistant

# Check ports
netstat -tulpn | grep 8090

# Check network
docker network inspect mynet
```

#### Inter-container communication not working
```bash
# Test connectivity between containers
docker exec dwh-assistant ping qdrant-mcp-server

# Check DNS resolving
docker exec dwh-assistant nslookup qdrant-mcp-server

# IMPORTANT: Verify correct port usage
# ✅ Correct: qdrant-mcp-server:8000 (internal container port)
# ❌ Wrong: qdrant-mcp-server:8083 (host port mapping)
```

#### API not responding
```bash
# Check health endpoint
curl -v http://localhost:8090/health

# Test with simple query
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

**Network architecture:**
- **dwh-assistant**: Port 8090, exposed to host
- **qdrant-mcp-server**: Port 8000 (internal), 8083 (host mapping)
- **qdrant**: Port 6333, database
- **Network**: `mynet` for inter-container communication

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

# FastAPI Server Configuration (for local development)
HOST=0.0.0.0
PORT=8091

# Qdrant Configuration (localhost for local development)
QDRANT_COLLECTION_NAME=dwh
QDRANT_MCP_URL=http://localhost:8000/mcp/

# Debug Configuration
DEBUG_MODE=true
INCLUDE_RAW_DATA=false

# System Configuration
PYTHON_PATH=/path/to/your/python/environment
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

### Useful container management commands

#### Basic management
```bash
# Show running containers
docker ps

# Show all containers (including stopped)
docker ps -a

# Stop container
docker stop dwh-assistant

# Start container again
docker start dwh-assistant

# Restart container
docker restart dwh-assistant

# Remove container
docker rm dwh-assistant

# Remove image
docker rmi dwh-assistant:latest
```

#### Monitoring and debugging
```bash
# Follow logs in real-time
docker logs -f dwh-assistant

# Show last 100 lines of logs
docker logs --tail 100 dwh-assistant

# Resource usage statistics
docker stats dwh-assistant

# Container information
docker inspect dwh-assistant

# Execute shell in running container
docker exec -it dwh-assistant /bin/bash
```

#### Cleanup and maintenance
```bash
# Remove unused containers
docker container prune

# Remove unused images
docker image prune

# Remove unused networks
docker network prune

# Complete cleanup
docker system prune -a
```
