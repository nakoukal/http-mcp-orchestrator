#!/bin/bash
# Run DWH Assistant container

set -e

# Configuration - edit these values according to your environment
NETWORK_NAME="mynet"
QDRANT_URL="http://qdrant:6333"
QDRANT_API_KEY="ZemanJeKunda"
QDRANT_MCP_URL="http://qdrant-mcp-server:8083"
OPENAI_API_KEY="sk-ai-gateway-prod-f636ada0-047b-45ea-965b-b302d47565bd-SgKNMOwD7Y4lvxL590AHS8JB2kCoqDTxVvHLEBnOTcQG5L5kXs"
OPENAI_BASE_URL="https://ai-gateway.vitesco.io/v1"
OPENAI_MODEL_NAME="anthropic.claude-3-5-sonnet-20240620-v1:0"

echo "🚀 Starting DWH Assistant container..."

# Check if network exists
if ! docker network ls | grep -q "$NETWORK_NAME"; then
    echo "❌ Network '$NETWORK_NAME' does not exist. Please create it first:"
    echo "   docker network create $NETWORK_NAME"
    exit 1
fi

# Stop existing container if running
docker stop dwh-assistant 2>/dev/null || true
docker rm dwh-assistant 2>/dev/null || true

# Start DWH Assistant
echo "Starting DWH Assistant..."
docker run -d \
    --name dwh-assistant \
    --network "$NETWORK_NAME" \
    -p 8090:8090 \
    -e OPENAI_API_KEY="$OPENAI_API_KEY" \
    -e OPENAI_MODEL_NAME="$OPENAI_MODEL_NAME" \
    -e OPENAI_BASE_URL="$OPENAI_BASE_URL" \
    -e QDRANT_URL="$QDRANT_URL" \
    -e QDRANT_API_KEY="$QDRANT_API_KEY" \
    -e QDRANT_COLLECTION_NAME="dwh" \
    -e QDRANT_MCP_URL="$QDRANT_MCP_URL" \
    -e DEBUG_MODE="false" \
    -e INCLUDE_RAW_DATA="false" \
    -v "$(pwd)/logs:/app/logs" \
    --restart unless-stopped \
    dwh-assistant:latest

echo "✅ Container started successfully!"

# Show running container
echo "Running container:"
docker ps | grep dwh-assistant

echo ""
echo "🔍 Health check:"
echo "DWH Assistant: http://localhost:8090/"
