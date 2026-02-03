#!/bin/bash
# Quick setup for Ollama provider

export LLM_PROVIDER=ollama
export OLLAMA_BASE_URL=http://localhost:11434/v1
export OLLAMA_MODEL=llama2:7b
export MAX_TOKENS=4000
export TEMPERATURE=0.3

echo "🦙 Configured for Ollama provider"
echo "   Model: $OLLAMA_MODEL"
echo "   Base URL: $OLLAMA_BASE_URL"
echo ""
echo "📋 Prerequisites:"
echo "   1. Install Ollama: curl -fsSL https://ollama.ai/install.sh | sh"
echo "   2. Start Ollama: ollama serve"
echo "   3. Pull model: ollama pull $OLLAMA_MODEL"
echo ""
echo "🚀 Run containers with: ./scripts/run_containers.sh"
