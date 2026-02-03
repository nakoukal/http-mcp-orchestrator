# DWH Assistant: LLM Provider Support - Implementation Summary

## ✅ Implementované změny

### 1. Core System Changes
- **`gateway.py`**: Přidán multi-provider support s abstraktní vrstvou pro LLM klienty
- **`AIAgentConfig`**: Rozšířena konfigurace o `provider` field a flexibilní API key
- **`DWHAssistantOrchestrator`**: Upraveno pro podporu různých LLM providerů
- **`create_ai_config()`**: Nová funkce pro vytvoření konfigurace z environment proměnných

### 2. Podporované LLM Providery
- **OpenAI**: Oficiální OpenAI API a kompatibilní služby (AWS Bedrock, Azure OpenAI)
- **Ollama**: Lokální spuštění LLM modelů (Llama2, CodeLlama, Mistral, atd.)
- **Rozšiřitelnost**: Snadné přidání dalších providerů (Anthropic, Hugging Face, atd.)

### 3. Environment Configuration
- **`.env.example`**: Kompletní příklad konfigurace pro oba providery
- **Flexibilní nastavení**: MAX_TOKENS, TEMPERATURE, model selection
- **Provider switching**: Jednoduchá změna pomocí `LLM_PROVIDER` proměnné

### 4. Docker Integration
- **`scripts/run_containers.sh`**: Aktualizován pro multi-provider support
- **Environment passing**: Všechny LLM proměnné předány do kontejneru
- **Dynamic configuration**: Možnost přepínání bez rebuild image

### 5. Documentation & Tools
- **`LLM_PROVIDERS.md`**: Kompletní guide pro konfiguraci a použití
- **`scripts/setup_openai.sh`**: Rychlé nastavení pro OpenAI
- **`scripts/setup_ollama.sh`**: Rychlé nastavení pro Ollama
- **`test_llm_providers.py`**: Automatizovaný test všech providerů

### 6. Backward Compatibility
- **Zachována kompatibilita**: Existující OpenAI konfigurace stále funguje
- **Default OpenAI**: Pokud není specifikován provider, použije se OpenAI
- **Migration path**: Snadný přechod z původní konfigurace

## 🚀 Použití

### OpenAI (Default)
```bash
export LLM_PROVIDER=openai
export OPENAI_API_KEY=sk-your-key
export OPENAI_MODEL=gpt-4
./scripts/run_containers.sh
```

### Ollama (Local)
```bash
export LLM_PROVIDER=ollama
export OLLAMA_MODEL=llama2:7b
export OLLAMA_BASE_URL=http://localhost:11434/v1
./scripts/run_containers.sh
```

### Quick Setup
```bash
# OpenAI setup
source scripts/setup_openai.sh
export OPENAI_API_KEY=sk-your-key
./scripts/run_containers.sh

# Ollama setup
source scripts/setup_ollama.sh
ollama serve &
ollama pull llama2:7b
./scripts/run_containers.sh
```

## 🧪 Testing

```bash
# Test all providers
python test_llm_providers.py

# Test specific configuration
python -c "
import os
os.environ['LLM_PROVIDER'] = 'ollama'
from gateway import create_ai_config
print(create_ai_config())
"
```

## 📋 Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `LLM_PROVIDER` | No | `openai` | Provider type: openai, ollama |
| `OPENAI_API_KEY` | Yes (OpenAI) | - | OpenAI API key |
| `OPENAI_MODEL` | No | `gpt-4` | OpenAI model name |
| `OPENAI_BASE_URL` | No | `https://api.openai.com/v1` | OpenAI API base URL |
| `OLLAMA_MODEL` | No | `llama2` | Ollama model name |
| `OLLAMA_BASE_URL` | No | `http://localhost:11434/v1` | Ollama API base URL |
| `OLLAMA_API_KEY` | No | - | Optional Ollama API key |
| `MAX_TOKENS` | No | `2000` | Maximum response tokens |
| `TEMPERATURE` | No | `0.7` | AI response temperature |

## 🔄 Migration Guide

### Z původní konfigurace:
```bash
# Starý způsob
OPENAI_API_KEY=sk-...
OPENAI_MODEL_NAME=gpt-4
```

### Na nový systém:
```bash
# Nový způsob
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4
```

## 📊 Výhody implementace

1. **Flexibilita**: Snadné přepínání mezi cloud a local LLM
2. **Úspora nákladů**: Možnost použití lokálních modelů
3. **Soukromí**: Offline zpracování s Ollama
4. **Rozšiřitelnost**: Jednoduchá integrace nových providerů
5. **Kompatibilita**: Zachována zpětná kompatibilita
6. **Testovatelnost**: Automatizované testy konfigurace

## 🔮 Budoucí možnosti

- **Anthropic Claude**: Přímá integrace Claude API
- **Hugging Face**: Podpora HF Transformers
- **Azure OpenAI**: Nativní Azure integrace
- **Custom Models**: Podpora vlastních fine-tuned modelů
- **Model Routing**: Automatický výběr nejlepšího modelu na základě dotazu
