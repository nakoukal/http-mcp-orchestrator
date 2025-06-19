# Changelog

## [2.1.0] - 2025-06-18 - HTTP-Only Architecture Simplification

### 🏗️ Major Architecture Simplification
- **HTTP-Only MCP Communication** - Removed all stdio/subprocess dependencies
- **Simplified server architecture** - `qdrant_server.py` removed, only `qdrant_server_http.py` needed
- **Pure container communication** - All MCP servers run as independent HTTP containers
- **Cleaner orchestrator logic** - `gateway.py` updated for HTTP-only communication

### 🗑️ Breaking Changes (Cleanup)
- **REMOVED**: `servers/qdrant_server.py` (stdio/subprocess logic no longer needed)
- **REMOVED**: stdio/subprocess imports from `gateway.py` 
- **UPDATED**: All MCP server configs set to HTTP endpoints
- **SIMPLIFIED**: Connection logic in orchestrator (HTTP-only)

### ✅ Technical Improvements
- **Standalone HTTP MCP servers** - Each server is self-contained HTTP service
- **Container-first design** - Architecture designed for containerized deployment
- **Cleaner dependencies** - No more MCP stdio client dependencies
- **Future-ready** - Easy to add new HTTP MCP servers (MySQL, File, HTTP client)

### 📚 Documentation Updates
- **README.md** - Updated architecture diagrams and HTTP-only communication flow
- **PROJECT_STRUCTURE.md** - Reflects simplified file structure
- **Container network examples** - Clear HTTP endpoint configurations

---

## [2.0.0] - 2025-06-18 - Production Docker Release

### 🎉 Major Features
- **Full Docker containerization** - Production-ready container with proper networking
- **Embedding API fixes** - Resolved environment variable issues (removed quotes)
- **Clean response composition** - Separate AI agents for orchestration vs user responses
- **Environment separation** - `.env` for Docker, `.env.local` for local development
- **OpenWebUI integration** - Tested and working with proper host-mode setup

### ✅ Fixed Issues
- **Embedding API connection errors** - Environment variables with quotes caused parsing issues
- **Container networking** - Proper use of container hostnames vs localhost
- **Response metadata pollution** - Structured server info no longer appears in user responses
- **Permission issues** - Fixed logs directory permissions in Docker container
- **Unified environment variables** - `EMBEDDING_MODEL` instead of duplicate `EMBEDDING_API_MODEL`

### 🔧 Technical Improvements
- Dual AI agents: `ai_agent` (orchestration) + `composition_agent` (user responses)
- Fallback logic for embedding API failures (graceful degradation to text search)
- Enhanced debugging with `/test-embedding` endpoint
- Cleaned up project structure (removed cache files, temporary files)
- Updated documentation with troubleshooting section

### 📚 Documentation Updates
- Complete README overhaul with Docker-first approach
- Production deployment patterns and docker-compose examples
- Troubleshooting guide for common issues
- Clear separation between local development and Docker deployment
- Environment variable configuration guide

### 🧪 Testing
- OpenWebUI pipe tests passing
- Embedding API tests working in both local and Docker environments
- Full end-to-end testing with semantic search

### ⚙️ Configuration Changes
- **Breaking:** Environment variables must not have quotes in Docker `.env`
- **Breaking:** Different URLs for local vs Docker environments
- **New:** `EMBEDDING_MODEL` replaces `EMBEDDING_API_MODEL`
- **New:** Separate `.env.local` for local development

### 🐳 Docker
- Production-ready Dockerfile with non-root user
- Automated build and run scripts
- Health check endpoints for monitoring
- Proper volume handling for logs

---

## [2.2.0] - 2025-06-19 - Production Docker Documentation & Polish

### 📚 Comprehensive Documentation Updates
- **README.md** - Kompletní návod na sestavení a spuštění kontejnerů v češtině
- **OPENWEBUI_INTEGRATION.md** - Docker setup pro OpenWebUI integraci
- **PROJECT_STRUCTURE.md** - Aktualizovaná kontejnerová architektura
- **CHANGELOG.md** - Přidány nejnovější změny

### 🐳 Docker Production Enhancements
- **Podrobný setup návod** - Krok za krokem instrukce pro Docker
- **Troubleshooting sekce** - Řešení běžných problémů s kontejnery
- **Správa kontejnerů** - Užitečné příkazy pro monitoring a debugging
- **Síťová architektura** - Vysvětlení komunikace mezi kontejnery

### ✅ Container Management
- **Build & Run scripts** - Ověřené `./scripts/build_containers.sh` a `run_containers.sh`
- **Health checks** - Funkční `/health` endpoint pro monitoring
- **Log management** - Strukturované logování s `docker logs`
- **Environment separation** - Jasné rozlišení `.env` vs `.env.local`

### 🔧 Technical Improvements
- **DISABLE_HOSTNAME_CONVERSION** - Správné použití Docker hostnames
- **PORT environment variable** - Konfigurovatelný port pro kontejner
- **Non-root user** - Bezpečnostní optimalizace v Dockerfile
- **Health endpoint** - Monitoring a diagnostika připravenosti služby

---

## [1.x] - Previous Versions

Legacy versions with manual setup and development-focused architecture.
