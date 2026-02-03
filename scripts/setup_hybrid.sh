#!/bin/bash
# Setup hybrid configuration: OpenAI for chat, Ollama for embeddings

export LLM_PROVIDER=openai

# OpenAI for main chat model (requires API key)
export OPENAI_MODEL=gpt-4
export OPENAI_BASE_URL=https://api.openai.com/v1

# Ollama for embeddings (local, free)
export EMBEDDING_MODEL_KEY=ollama
export EMBEDDING_BASE_URL=http://localhost:11434/v1

echo "🤖 Configured hybrid LLM setup:"
echo "   Chat Model: OpenAI GPT-4 (cloud)"
echo "   Embeddings: Ollama (local)"
echo ""
echo "⚠️  Prerequisites:"
echo "   1. Set OPENAI_API_KEY: export OPENAI_API_KEY=sk-your-key"
echo "   2. Start Ollama: ollama serve"
echo "   3. Pull embedding model: ollama pull nomic-embed-text"
echo ""
echo "🚀 Run containers with: ./scripts/run_containers.sh"