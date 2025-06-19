# DWH Assistant - Project Structure (HTTP-Only Architecture)

## 📁 Simplified Project Organization

```
dwh-assistant/
├── README.md                    # Main documentation
├── config.yaml                  # Configuration (Czech system messages)
├── gateway.py                   # AI orchestrator (HTTP-only MCP communication)
├── openwebui_fnc.py            # OpenWebUI integration pipe
├── requirements.txt             # Python dependencies
├── Dockerfile                   # Container configuration
├── .env                        # Production environment (Docker)
├── .env.local                  # Local development environment
├── run_local.sh                # Local development script
│
├── scripts/                     # Container management scripts
│   ├── build_containers.sh     # Build Docker containers
│   ├── run_containers.sh       # Run Docker containers
│   ├── stop_containers.sh      # Stop Docker containers
│   ├── run_gateway.sh          # Start gateway with logging
│   ├── run_manual_tests.sh     # Run manual HTTP API tests
│   ├── run_tests.sh            # Run all pytest tests
│   ├── simple_api_test.sh      # Simple API functionality test
│   └── simple_ctr_test.sh      # CTR-specific DWH tests
│
├── servers/                     # HTTP MCP servers (containerized)
│   └── qdrant_server_http.py   # Standalone HTTP MCP server for Qdrant
│
├── tools/                       # Helper tools and utilities
│   └── qdrant_tools.py         # Qdrant integration tools
│
├── tests/                       # All test files
│   ├── __init__.py             
│   ├── http_test_gateway_new.py    # HTTP gateway tests
│   ├── test_complete_mcp_workflow.py # MCP workflow tests
│   ├── test_gateway.py         # Gateway unit tests
│   ├── test_qdrant_server.py   # Qdrant server tests
│   └── test_streamable_http.py # HTTP transport tests
│
└── logs/                        # Application logs
    ├── gateway.log             # Main gateway logs
    └── dwh_assistant_production.log # Production logs
```

## 🐳 Container Architecture

### HTTP-Only Communication
```
Client → dwh-assistant:8090 (orchestrator) → HTTP → qdrant-mcp-server:8083 → qdrant:6333
                              ↓
                              HTTP → future-mcp-servers (mysql:8084, http:8085)
```

### Docker Network Setup
```bash
# Vytvoření sítě pro kontejnery
docker network create mynet

# Kontejnery v síti mynet:
# - dwh-assistant:8090 (hlavní orchestrator, exponován na localhost:8090)
# - qdrant-mcp-server:8083 (MCP server pro Qdrant)
# - qdrant:6333 (Qdrant databáze)
```

### Container Volumes & Persistence
```
dwh-assistant/
├── logs/                        # Logy aplikace (namountované do kontejneru)
├── .env                        # Environment pro Docker kontejnery
├── .env.local                  # Environment pro lokální vývoj
└── Dockerfile                  # Optimalizovaný production Dockerfile
```

## 🚀 Quick Start

### 1. Container Deployment (Recommended)
```bash
# Build and run containers
./scripts/build_containers.sh
./scripts/run_containers.sh

# Check status
docker ps | grep dwh
```

### 2. Local Development
```bash
# Start local development
./run_local.sh

# CTR-specific test
./simple_ctr_test.sh

# All pytest tests
./run_tests.sh
```

### 3. API Testing
```bash
# Test HTTP MCP communication
curl -X POST http://localhost:8090/query \
  -H "Content-Type: application/json" \
  -d '{"text": "What collections do we have in database?"}'

# Test vector search
curl -X POST http://localhost:8090/query \
  -H "Content-Type: application/json" \
  -d '{"text": "Jak exportovat data z DWH?"}'
```

## 📋 Architecture Status

✅ **HTTP-ONLY ARCHITECTURE COMPLETED:**
- ✅ Removed stdio/subprocess dependencies
- ✅ Pure HTTP communication between containers
- Proper project structure with organized directories
- All functionality tested and working
- Czech user interface preserved in config.yaml
- Clean git history with organized commits

🔧 **ARCHITECTURE:**
- Main gateway (`gateway.py`) - AI-powered MCP orchestrator
- Qdrant server (`servers/qdrant_server.py`) - Vector search MCP server
- Tool integrations (`tools/qdrant_tools.py`) - Helper utilities
- Comprehensive test suite in `tests/` directory
- Production-ready shell scripts in `scripts/` directory

📚 **DOCUMENTATION:**
- English developer documentation
- Czech system messages for users
- API examples and usage guides
- Complete project structure overview

The dwh-assistant project is now fully organized and ready for production use! 🎉
