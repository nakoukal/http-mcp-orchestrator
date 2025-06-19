# DWH Assistant - Clean Architecture Documentation

## Overview

This document describes the refactored DWH Assistant architecture that implements proper separation of concerns and follows MCP (Model Context Protocol) standards.

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    DWH Assistant Orchestrator                   │
│                   (refactored_gateway.py)                      │
│                                                                 │
│  • AI query analysis and tool selection                        │
│  • Response composition with LLM                               │
│  • RESTful API endpoints                                       │
└─────────────────────┬───────────────────────────────────────────┘
                      │
                      v
┌─────────────────────────────────────────────────────────────────┐
│                      Tool Manager                               │
│                   (tools/tool_manager.py)                      │
│                                                                 │
│  • Manages all MCP client tools                                │
│  • Tool selection and ranking                                  │
│  • Unified interface for tool operations                       │
└─────────────────────┬───────────────────────────────────────────┘
                      │
                      v
┌─────────────────────────────────────────────────────────────────┐
│                     MCP Client Tools                            │
│                                                                 │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐  │
│  │  Qdrant Tool    │  │  MySQL Tool     │  │   HTTP Tool     │  │
│  │                 │  │   [TODO]        │  │   [TODO]        │  │
│  │ • Vector search │  │ • SQL queries   │  │ • API calls     │  │
│  │ • Embeddings    │  │ • DB operations │  │ • Web scraping  │  │
│  │ • Collections   │  │ • Joins         │  │ • Downloads     │  │
│  └─────────────────┘  └─────────────────┘  └─────────────────┘  │
└─────────────────────┬───────────────────────────────────────────┘
                      │
                      v
┌─────────────────────────────────────────────────────────────────┐
│                   MCP Servers (Containerized)                   │
│                                                                 │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐  │
│  │ mcp-server-     │  │ mcp-server-     │  │ mcp-server-     │  │
│  │    qdrant       │  │    mysql        │  │    http         │  │
│  │                 │  │                 │  │                 │  │
│  │ Port: 8083      │  │ Port: 8084      │  │ Port: 8085      │  │
│  │ Protocol: MCP   │  │ Protocol: MCP   │  │ Protocol: MCP   │  │
│  │ Network: mynet  │  │ Network: mynet  │  │ Network: mynet  │  │
│  └─────────────────┘  └─────────────────┘  └─────────────────┘  │
└─────────────────────────────────────────────────────────────────┘

### 🐳 Docker Network Architecture
```
Docker Network: mynet
├── dwh-assistant:8090        # Hlavní orchestrator (exponován na localhost:8090)
├── qdrant-mcp-server:8083    # MCP server pro Qdrant (interní komunikace)
├── qdrant:6333              # Qdrant databáze (interní komunikace)
└── [future-services]        # Budoucí MCP servery
```
└─────────────────────────────────────────────────────────────────┘
```

## Key Components

### 1. DWH Assistant Orchestrator (`refactored_gateway.py`)

**Role:** Main entry point and AI-powered query coordinator
**Responsibilities:**
- Receive user queries via REST API
- Analyze queries using AI to understand intent
- Coordinate with Tool Manager for tool selection
- Compose intelligent responses using LLM
- Handle API endpoints and request/response formatting

**Key Features:**
- Clean, simplified codebase
- AI-powered query analysis
- Automatic tool selection
- Response composition with context
- RESTful API with proper error handling

### 2. Tool Manager (`tools/tool_manager.py`)

**Role:** Central manager for all MCP client tools
**Responsibilities:**
- Initialize and manage all available tools
- Analyze queries and rank tools by suitability
- Execute operations through appropriate tools
- Provide unified interface for orchestrator
- Handle tool lifecycle (startup/shutdown)

**Key Features:**
- Tool registration and discovery
- Confidence-based tool selection
- Parallel tool initialization
- Automatic failover between tools
- Comprehensive tool status reporting

### 3. Base Tool Interface (`tools/base_tool.py`)

**Role:** Abstract base class defining standard tool interface
**Responsibilities:**
- Define common interface for all MCP tools
- Standardize tool initialization and shutdown
- Provide query analysis framework
- Ensure consistent tool behavior

**Key Features:**
- Abstract base class with required methods
- Standardized initialization/shutdown
- Query confidence scoring
- Server capability reporting
- Consistent error handling

### 4. Qdrant MCP Tool (`tools/qdrant_mcp_tool.py`)

**Role:** MCP client for Qdrant vector database operations
**Responsibilities:**
- Connect to mcp-server-qdrant using MCP protocol
- Provide vector search capabilities
- Generate embeddings for semantic search
- Handle collection operations
- Implement proper MCP client workflow

**Key Features:**
- Official MCP Client SDK integration (when available)
- HTTP fallback for compatibility
- Automatic embedding generation
- Semantic search operations
- Proper MCP protocol compliance

## Comparison with Previous Architecture

### Before (Problems)
```
gateway.py (1275 lines)
├── Custom HTTP MCP implementation
├── Hardcoded server configurations
├── Mixed responsibilities (routing + tool logic)
├── Duplicate tool implementations
├── Confusing naming (servers vs tools)
└── Direct HTTP calls to MCP servers

servers/qdrant_server_http.py (327 lines)
├── Actually an MCP client, not server
├── Custom HTTP implementation
├── Redundant with gateway.py logic
└── Confusing name and purpose

tools/qdrant_tools.py (306 lines)
├── Manual MCP protocol implementation
├── HTTP-only communication
├── No standard interface
└── Tightly coupled to specific implementation
```

### After (Solutions)
```
refactored_gateway.py (400 lines)
├── Clean orchestrator role
├── AI-powered query analysis
├── Standardized tool interface
├── Proper separation of concerns
└── Clear API endpoints

tools/tool_manager.py (200 lines)
├── Centralized tool management
├── Confidence-based selection
├── Unified tool interface
└── Lifecycle management

tools/qdrant_mcp_tool.py (300 lines)
├── Proper MCP client implementation
├── Official MCP SDK support
├── HTTP fallback compatibility
├── Standard tool interface
└── Clear naming and purpose

tools/base_tool.py (100 lines)
├── Abstract base class
├── Standardized interface
├── Consistent behavior
└── Documentation requirements
```

## Benefits of New Architecture

### 1. **Separation of Concerns**
- Orchestrator focuses on query analysis and response composition
- Tool Manager handles tool selection and execution
- Each tool is responsible for specific MCP server communication
- Clear boundaries between components

### 2. **Standardization**
- All tools implement the same interface (BaseMCPTool)
- Consistent initialization, execution, and shutdown patterns
- Standardized error handling and logging
- Proper MCP protocol compliance

### 3. **Extensibility**
- Easy to add new tools (MySQL, HTTP, File, etc.)
- Tool registration happens automatically
- New tools just need to inherit from BaseMCPTool
- No changes required in orchestrator for new tools

### 4. **Maintainability**
- Much smaller, focused files
- Clear naming conventions
- Comprehensive documentation
- Proper error handling and logging

### 5. **Reliability**
- Proper cleanup and resource management
- Automatic failover between tools
- Comprehensive error handling
- Health checks and status reporting

## API Endpoints

### Main Endpoints

#### `POST /query`
Process user queries through the tool system.

**Request:**
```json
{
  "query": "Jak vyhledat sériová čísla v DWH?",
  "context": {"source": "user_interface"},
  "preferred_tools": ["qdrant"],
  "include_raw_data": false
}
```

**Response:**
```json
{
  "success": true,
  "query": "Jak vyhledat sériová čísla v DWH?",
  "answer": "Pro vyhledání sériových čísel v DWH...",
  "tool_used": "qdrant",
  "confidence": 0.85,
  "results_found": 5,
  "search_metadata": {
    "collection": "dwh",
    "search_type": "semantic_vector_search"
  }
}
```

#### `GET /status`
Get orchestrator and tool status.

**Response:**
```json
{
  "initialized": true,
  "tools": {
    "qdrant": {
      "name": "qdrant_tool",
      "description": "Vector database search, embeddings, semantic search",
      "operations": ["search_vectors", "search_semantic", "list_collections"],
      "server": "Qdrant Vector Database",
      "server_url": "http://localhost:8083/mcp/",
      "capabilities": {
        "tools": ["search_vectors", "search_text", "list_collections"],
        "protocol": "MCP",
        "transport": "stdio"
      }
    }
  }
}
```

#### `GET /tools`
Get information about available tools.

#### `GET /health`
Health check endpoint.

## Environment Variables

### Required
- `OPENAI_API_KEY` - OpenAI API key for AI agent
- `QDRANT_MCP_URL` - URL of Qdrant MCP server (default: http://localhost:8083/mcp/)

### Optional
- `OPENAI_BASE_URL` - OpenAI API base URL (default: https://api.openai.com/v1)
- `OPENAI_MODEL` - Model for query analysis (default: gpt-4o-mini)
- `EMBEDDING_MODEL` - Model for embeddings (default: text-embedding-3-small)
- `QDRANT_COLLECTION_NAME` - Default Qdrant collection (default: dwh)
- `HOST` - Server host (default: 0.0.0.0)
- `PORT` - Server port (default: 8080)
- `DEBUG_MODE` - Enable debug mode (default: false)
- `INCLUDE_RAW_DATA` - Include raw data in responses (default: false)

## Running the System

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Set Environment Variables  
```bash
cp config.yaml.example config.yaml
# Edit config.yaml with your settings
```

### 3. Start MCP Servers (Docker)
```bash
# Vytvoření Docker sítě
docker network create mynet

# Spuštění Qdrant MCP serveru
docker run -d \
  --name qdrant-mcp-server \
  --network mynet \
  -p 8083:8083 \
  --env-file .env \
  mcp-server-qdrant:latest

# Spuštění hlavního DWH Assistant kontejneru
docker run -d \
  --name dwh-assistant \
  --network mynet \
  -p 8090:8090 \
  --env-file .env \
  --restart unless-stopped \
  dwh-assistant:latest
```

### 4. Start Orchestrator
```bash
python refactored_gateway.py
```

### 5. Test the System
```bash
python test_refactored_architecture.py
```

## Testing

The system includes comprehensive tests:

- **Tool Manager Tests**: Tool initialization, selection, and execution
- **Orchestrator Tests**: Full end-to-end query processing
- **Integration Tests**: Real MCP server communication
- **API Tests**: RESTful endpoint testing

Run tests:
```bash
python test_refactored_architecture.py
```

## Migration from Old Architecture

### Files to Remove/Replace
1. `gateway.py` → `refactored_gateway.py`
2. `servers/qdrant_server_http.py` → Remove (functionality moved to tools)
3. `tools/qdrant_tools.py` → `tools/qdrant_mcp_tool.py`

### Configuration Changes
- Update Docker configurations to use new gateway
- Update environment variable names if needed
- Test all endpoints with new API structure

### Backward Compatibility
- The new system provides the same REST API endpoints
- Response formats are compatible with existing clients
- Environment variables remain the same

## Future Enhancements

### 1. Additional Tools
- **MySQL Tool**: SQL database operations
- **HTTP Tool**: API calls and web scraping
- **File Tool**: File system operations
- **SMTP Tool**: Email operations
- **Redmine Tool**: Issue tracking operations

### 2. Advanced Features
- Tool chaining (use multiple tools for complex queries)
- Query caching and optimization
- Advanced AI prompt engineering
- Performance monitoring and metrics
- Tool-specific configuration management

### 3. MCP Protocol Enhancements
- Full MCP SDK integration when stable
- Advanced MCP features (resources, prompts, sampling)
- MCP server discovery and registration
- Dynamic tool loading and unloading

## Troubleshooting

### Common Issues

1. **Tool initialization fails**
   - Check MCP server containers are running
   - Verify environment variables are set
   - Check network connectivity to MCP servers

2. **No tools selected for query** 
   - Review query analysis logic in tools
   - Check confidence scoring thresholds
   - Verify tool registration in ToolManager

3. **MCP communication errors**
   - Check MCP server logs
   - Verify MCP protocol compliance
   - Test with HTTP fallback mode

4. **AI response generation fails**
   - Check OpenAI API key and connectivity
   - Verify model availability
   - Review prompt formatting

### Debug Mode
Enable debug mode for detailed logging:
```bash
export DEBUG_MODE=true
python refactored_gateway.py
```

This will provide detailed logs for:
- Tool initialization process
- Query analysis and tool selection
- MCP communication details
- AI prompt and response generation
- Error stack traces and debugging info
