#!/bin/bash
# Quick setup for OpenAI provider

export LLM_PROVIDER=openai
export OPENAI_MODEL=gpt-4
export OPENAI_BASE_URL=https://api.openai.com/v1
export MAX_TOKENS=2000
export TEMPERATURE=0.7

echo "🤖 Configured for OpenAI provider"
echo "   Model: $OPENAI_MODEL"
echo "   Base URL: $OPENAI_BASE_URL"
echo ""
echo "⚠️  Make sure to set OPENAI_API_KEY environment variable:"
echo "   export OPENAI_API_KEY=sk-your-api-key"
echo ""
echo "🚀 Run containers with: ./scripts/run_containers.sh"
