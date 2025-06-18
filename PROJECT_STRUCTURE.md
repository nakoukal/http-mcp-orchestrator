# DWH Assistant - Project Structure

## 📁 Project Organization

```
dwh-assistant/
├── README.md                    # Main documentation (English)
├── config.yaml                  # Configuration (Czech system messages)
├── gateway.py                   # Main DWH Assistant application
├── requirements.txt             # Python dependencies
├── Dockerfile.dwh-assistant     # Docker configuration
│
├── scripts/                     # All shell scripts
│   ├── run_gateway.sh          # Start DWH Assistant with logging
│   ├── run_manual_tests.sh     # Run manual HTTP API tests
│   ├── run_tests.sh            # Run all pytest tests
│   ├── simple_api_test.sh      # Simple API functionality test
│   └── simple_ctr_test.sh      # CTR-specific DWH tests
│
├── servers/                     # MCP servers
│   └── qdrant_server.py        # Qdrant MCP server implementation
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

## 🚀 Quick Start

### 1. Start DWH Assistant
```bash
cd scripts/
./run_gateway.sh
```

### 2. Run Tests
```bash
# Simple API test
./simple_api_test.sh

# CTR-specific test
./simple_ctr_test.sh

# All pytest tests
./run_tests.sh
```

### 3. API Usage
```bash
# List collections
curl -X POST http://localhost:8090/query \
  -H "Content-Type: application/json" \
  -d '{"text": "What collections do we have in database?"}'

# Collection info
curl -X POST http://localhost:8090/query \
  -H "Content-Type: application/json" \
  -d '{"text": "Information about dwh collection"}'
```

## 📋 Project Status

✅ **COMPLETED:**
- Complete English translation of all documentation and code comments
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
