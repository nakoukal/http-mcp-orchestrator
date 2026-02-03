#!/bin/bash
# Run DWH Assistant container with configurable LLM providers

set -e

# ======================
# Default Configuration
# ======================
NETWORK_NAME="mynet"
QDRANT_URL="http://qdrant:6333"
QDRANT_API_KEY="${QDRANT_API_KEY:-}"
QDRANT_MCP_URL="http://qdrant-mcp-server:8000/mcp/"

# LLM Provider Configuration (can be overridden by environment variables)
LLM_PROVIDER="${LLM_PROVIDER:-openai}"

# OpenAI Configuration (used when LLM_PROVIDER=openai)
OPENAI_API_KEY="${OPENAI_API_KEY:-}"
OPENAI_BASE_URL="${OPENAI_BASE_URL:-https://api.openai.com/v1}"
OPENAI_MODEL="${OPENAI_MODEL:-gpt-4}"

# Embedding Model Configuration (optional - separate API key and URL for embeddings)
EMBEDDING_MODEL_KEY="${EMBEDDING_MODEL_KEY:-}"
EMBEDDING_BASE_URL="${EMBEDDING_BASE_URL:-}"

# Ollama Configuration (used when LLM_PROVIDER=ollama)
OLLAMA_BASE_URL="${OLLAMA_BASE_URL:-http://ollama:11434}"
OLLAMA_MODEL="${OLLAMA_MODEL:-llama2}"
OLLAMA_API_KEY="${OLLAMA_API_KEY:-}"

# AI Response Settings
MAX_TOKENS="${MAX_TOKENS:-2000}"
TEMPERATURE="${TEMPERATURE:-0.7}"

echo "🚀 Starting DWH Assistant container with LLM Provider: $LLM_PROVIDER"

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
    -e LLM_PROVIDER="$LLM_PROVIDER" \
    -e OPENAI_API_KEY="$OPENAI_API_KEY" \
    -e OPENAI_MODEL="$OPENAI_MODEL" \
    -e OPENAI_BASE_URL="$OPENAI_BASE_URL" \
    -e EMBEDDING_MODEL_KEY="$EMBEDDING_MODEL_KEY" \
    -e EMBEDDING_BASE_URL="$EMBEDDING_BASE_URL" \
    -e OLLAMA_BASE_URL="$OLLAMA_BASE_URL" \
    -e OLLAMA_MODEL="$OLLAMA_MODEL" \
    -e OLLAMA_API_KEY="$OLLAMA_API_KEY" \
    -e MAX_TOKENS="$MAX_TOKENS" \
    -e TEMPERATURE="$TEMPERATURE" \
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
echo "🤖 LLM Provider Configuration:"
echo "   Provider: $LLM_PROVIDER"
if [ "$LLM_PROVIDER" = "openai" ]; then
    echo "   Model: $OPENAI_MODEL"
    echo "   Base URL: $OPENAI_BASE_URL"
elif [ "$LLM_PROVIDER" = "ollama" ]; then
    echo "   Model: $OLLAMA_MODEL"
    echo "   Base URL: $OLLAMA_BASE_URL"
fi

echo ""
echo "🔍 Health check:"
echo "   DWH Assistant: http://localhost:8090/"
echo ""
echo "💡 To change LLM provider, set environment variables before running:"
echo "   export LLM_PROVIDER=ollama"
echo "   export OLLAMA_MODEL=llama2:7b"
echo "   ./scripts/run_containers.sh"
