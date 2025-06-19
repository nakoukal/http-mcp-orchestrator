# OpenWebUI Integration for DWH Assistant

This document describes how to integrate DWH Assistant with OpenWebUI using the custom pipe function.

## 📋 Overview

The `openwebui_fnc.py` file contains a OpenWebUI pipe that connects to our DWH Assistant orchestrator, enabling seamless integration between OpenWebUI chat interface and our intelligent data warehouse assistant.

## 🔧 Configuration

### Valves (Configuration Parameters)

| Parameter | Default | Description |
|-----------|---------|-------------|
| `dwh_assistant_url` | `http://localhost:8090/query` | URL of DWH Assistant orchestrator |
| `dwh_bearer_token` | `""` | Optional bearer token for authentication |
| `emit_interval` | `2.0` | Interval between status emissions (seconds) |
| `enable_status_indicator` | `true` | Enable/disable status indicator |
| `request_timeout` | `120` | Timeout for DWH Assistant calls (seconds) |
| `include_raw_data` | `false` | Include raw response data for debugging |

### 🐳 Docker Integration

**Síťová architektura:**
- **OpenWebUI**: Běží v host mode (`--net=host`) pro přístup k localhost
- **DWH Assistant**: Běží v Docker síti `mynet`, exponovaný na `localhost:8090`
- **Komunikace**: OpenWebUI → `http://localhost:8090/query` → DWH Assistant kontejner

### Fixed Parameters (Hardcoded)

These parameters are automatically set for optimal DWH performance:

```python
{
  "context": {"domain": "data_warehouse"},
  "prefer_servers": ["qdrant_server"]
}
```

## 🚀 Installation

### 1. Copy the pipe file
```bash
cp openwebui_fnc.py /path/to/openwebui/pipes/
```

### 2. Restart OpenWebUI
```bash
# Restart your OpenWebUI instance
docker restart openwebui
# or
systemctl restart openwebui
```

### 3. Configure the pipe
1. Go to OpenWebUI admin panel
2. Navigate to "Functions" or "Pipes"
3. Find "DWH Assistant Pipe"
4. Configure the valves as needed

## 💡 Usage

### Basic Usage
1. Open OpenWebUI chat interface
2. Enable "DWH Assistant Pipe" for your conversation
3. Ask questions about data warehouse:
   - "Jak nejrychleji vyhledat data v DWH?"
   - "Jaké kolekce máme v databázi?"
   - "Jak použít clipboard v DWH?"

### Example Conversation
```
User: Jak najdu informace o výrobku pomocí sériového čísla?

DWH Assistant: Na základě poskytnutých informací jsem sestavil odpověď na váš dotaz...

[AI-processed response with links and images from DWH documentation]
```

## 🔄 Workflow

1. **User Input**: User types question in OpenWebUI
2. **Pipe Processing**: `openwebui_fnc.py` captures the message
3. **API Call**: Pipe calls DWH Assistant orchestrator at `/query`
4. **AI Processing**: Orchestrator processes query using:
   - Qdrant vector search
   - AI composition with Czech system message
   - Intelligent response formatting
5. **Response**: AI-processed response returned directly to OpenWebUI chat

## 📊 Response Format

The pipe extracts and returns only the AI-processed response:

**DWH Assistant API Response:**
```json
{
  "success": true,
  "response": "AI-processed Czech response with Markdown formatting",
  "composition_type": "ai_intelligent",
  "orchestration_info": {...}
}
```

**OpenWebUI Pipe Output:**
```
"AI-processed Czech response with Markdown formatting"
```

Only the `response` field content is displayed to the user for clean conversation flow.

## 🛠️ Debugging

### Enable Debug Mode
Set `include_raw_data: true` in valves to include raw response data for debugging.

### Common Issues

1. **Connection timeout**: Increase `request_timeout` value
2. **Authentication error**: Set `dwh_bearer_token` if required
3. **No response**: Check DWH Assistant is running on correct URL

### Log Monitoring
```bash
# Monitor DWH Assistant logs
tail -f /home/ubuntu/develop/dwh-assistant/logs/dwh_assistant.log

# Monitor OpenWebUI logs
docker logs -f openwebui
```

## 🔐 Security

- **Authentication**: Optional bearer token support
- **Input validation**: Automatic sanitization of user input
- **Error handling**: Graceful error messages without exposing internals
- **Timeout protection**: Configurable request timeouts

## 🎯 Benefits

- **Seamless Integration**: Natural conversation flow in OpenWebUI
- **Intelligent Responses**: AI-processed answers in Czech
- **Rich Content**: Supports Markdown, links, and images
- **Performance Optimized**: Efficient communication with orchestrator
- **Error Resilient**: Graceful handling of connection issues

## 📝 Customization

### Custom Context
To modify the fixed context, edit the payload in `openwebui_fnc.py`:

```python
payload = {
    "text": question,
    "context": {
        "domain": "data_warehouse",
        "user_type": "analyst",  # Custom addition
        "language": "cs"         # Custom addition
    },
    "prefer_servers": ["qdrant_server"],
    "include_raw_data": self.valves.include_raw_data
}
```

### Status Messages
Customize status emissions by modifying the `emit_status` calls:

```python
await self.emit_status(
    __event_emitter__, "info", "Custom status message...", False
)
```

## 📋 Requirements

- OpenWebUI instance with pipe support
- DWH Assistant running on accessible URL
- Python 3.8+ for pipe execution
- Network connectivity between OpenWebUI and DWH Assistant

## 🚀 Quick Docker Setup

```bash
# 1. Ujistěte se, že DWH Assistant kontejner běží
docker ps | grep dwh-assistant

# 2. Pokud neběží, spusťte ho:
docker run -d \
  --name dwh-assistant \
  --network mynet \
  -p 8090:8090 \
  --env-file .env \
  --restart unless-stopped \
  dwh-assistant:latest

# 3. Ověřte funkčnost API
curl http://localhost:8090/health

# 4. Test pipe integrace
curl -X POST http://localhost:8090/query \
  -H "Content-Type: application/json" \
  -d '{
    "query": "Test otázka pro DWH",
    "context": {"domain": "data_warehouse"},
    "prefer_servers": ["qdrant_server"]
  }'
```

### 🔧 OpenWebUI Configuration for Docker

**Spuštění OpenWebUI v host mode:**
```bash
docker run -d \
  --name openwebui \
  --net=host \
  -v openwebui:/app/backend/data \
  -e OPENAI_API_KEY=your_key \
  ghcr.io/open-webui/open-webui:main
```

**Pipe konfigurace:**
- `dwh_assistant_url`: `http://localhost:8090/query` (DWH Assistant je dostupný na localhost:8090)
- `request_timeout`: `120` (doporučeno pro komplexní dotazy)

This integration provides a seamless bridge between OpenWebUI's chat interface and DWH Assistant's intelligent orchestration capabilities.
