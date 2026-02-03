# LLM Provider Configuration Guide

DWH Assistant nyní podporuje více LLM providerů. Můžete jednoduše p## 🔑 Embedding Model Configuration

### Co jsou EMBEDDING_MODEL_KEY a EMBEDDING_BASE_URL?
Tyto proměnné umožňují použití separátního API klíče a base URL pro embedding operace. To je užitečné když:
- Máte různé účty pro chat a embedding služby
- Chcete oddělit náklady pro různé typy operací
- Používáte různé providery pro chat vs embeddings
- Embeddings běží na jiném serveru než hlavní LLM model

### Použití:
```bash
# Stejný provider a klíč pro chat i embeddings (default)
OPENAI_API_KEY=sk-main-key
OPENAI_BASE_URL=https://api.openai.com/v1

# Separátní embedding server (například lokální Ollama pro embeddings)
OPENAI_API_KEY=sk-chat-key
OPENAI_BASE_URL=https://api.openai.com/v1
EMBEDDING_MODEL_KEY=ollama
EMBEDDING_BASE_URL=http://localhost:11434/v1

# Úplně jiný embedding provider
OPENAI_API_KEY=sk-openai-key
OPENAI_BASE_URL=https://api.openai.com/v1
EMBEDDING_MODEL_KEY=sk-cohere-key
EMBEDDING_BASE_URL=https://api.cohere.ai/v1
```

**Poznámka**: Pokud EMBEDDING_MODEL_KEY nebo EMBEDDING_BASE_URL nejsou nastaveny, použijí se hlavní hodnoty (OPENAI_API_KEY a OPENAI_BASE_URL).i poskytovateli pomocí environment proměnných.

## 🚀 Podporované LLM Providery

### 1. OpenAI (Default)
- **Popis**: Oficiální OpenAI API nebo kompatibilní služby
- **Podporované modely**: GPT-4, GPT-3.5-turbo, Claude (přes proxy)
- **Výhody**: Vysoká kvalita odpovědí, rychlé zpracování
- **Nevýhody**: Vyžaduje API klíč, platené služby

### 2. Ollama (Local LLM)
- **Popis**: Lokální spuštění LLM modelů bez internetu
- **Podporované modely**: Llama2, CodeLlama, Mistral, Phi-3, atd.
- **Výhody**: Zdarma, offline, soukromí dat
- **Nevýhody**: Vyžaduje výkonnější hardware, pomalejší než cloud API

## ⚙️ Konfigurace Environment Proměnných

Zkopírujte `.env.example` do `.env` a upravte podle potřeby:

```bash
cp .env.example .env
```

### OpenAI Konfigurace
```bash
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-your-api-key-here
OPENAI_MODEL=gpt-4
OPENAI_BASE_URL=https://api.openai.com/v1
# AI Response Settings
MAX_TOKENS=2000
TEMPERATURE=0.7

# Embedding Model Configuration (optional)
# Use separate API key and base URL for embedding operations
EMBEDDING_MODEL_KEY=sk-your-embedding-api-key
EMBEDDING_BASE_URL=https://embedding-api.example.com/v1
```

### Ollama Konfigurace
```bash
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434/v1
OLLAMA_MODEL=llama2:7b
MAX_TOKENS=4000
TEMPERATURE=0.3
```

## 🐳 Docker Deployment s různými LLM providery

### Scénář 1: OpenAI v Dockeru
```bash
# Nastavte proměnné před spuštěním
export LLM_PROVIDER=openai
export OPENAI_API_KEY=sk-your-key
export OPENAI_MODEL=gpt-4

# Spusťte kontejnery
./scripts/run_containers.sh
```

### Scénář 2: Ollama + DWH Assistant v Docker síti
```bash
# 1. Vytvořte Docker síť
docker network create dwh-assistant-network

# 2. Spusťte Ollama kontejner
docker run -d --name ollama \
  --network dwh-assistant-network \
  -p 11434:11434 \
  -v ollama-data:/root/.ollama \
  ollama/ollama

# 3. Stáhněte model do Ollama
docker exec ollama ollama pull llama2:7b

# 4. Nastavte DWH Assistant environment
export LLM_PROVIDER=ollama
export OLLAMA_BASE_URL=http://ollama:11434/v1
export OLLAMA_MODEL=llama2:7b

# 5. Spusťte DWH Assistant
./scripts/run_containers.sh
```

### Scénář 3: OpenAI pro chat, Ollama pro embeddings
```bash
# OpenAI pro hlavní chat model
export LLM_PROVIDER=openai
export OPENAI_API_KEY=sk-your-openai-key
export OPENAI_MODEL=gpt-4
export OPENAI_BASE_URL=https://api.openai.com/v1

# Ollama pro embeddings (levnější, lokální)
export EMBEDDING_MODEL_KEY=ollama
export EMBEDDING_BASE_URL=http://localhost:11434/v1

# Spusťte DWH Assistant
./scripts/run_containers.sh
```

### Scénář 4: Ollama lokálně, DWH Assistant v Dockeru
```bash
# 1. Spusťte Ollama lokálně
ollama serve &
ollama pull llama2:7b

# 2. Nastavte proměnné pro Docker
export LLM_PROVIDER=ollama
export OLLAMA_BASE_URL=http://host.docker.internal:11434/v1
export OLLAMA_MODEL=llama2:7b

# 3. Spusťte DWH Assistant
./scripts/run_containers.sh
```

## � Embedding Model Configuration

### Co je EMBEDDING_MODEL_KEY?
EMBEDDING_MODEL_KEY umožňuje použití separátního API klíče pro embedding operace. To je užitečné když:
- Máte různé účty pro chat a embedding služby
- Chcete oddělit náklady pro různé typy operací
- Používáte různé providery pro chat vs embeddings

### Použití:
```bash
# Stejný klíč pro chat i embeddings (default)
OPENAI_API_KEY=sk-main-key

# Separátní klíče
OPENAI_API_KEY=sk-chat-key
EMBEDDING_MODEL_KEY=sk-embedding-key
```

**Poznámka**: Pokud EMBEDDING_MODEL_KEY není nastaven, použije se hlavní API klíč (OPENAI_API_KEY nebo OLLAMA_API_KEY).

## �🔧 Výběr správného modelu

### Pro OpenAI:
- **gpt-4**: Nejlepší kvalita, pomalejší, dražší
- **gpt-4-turbo**: Rychlejší verze GPT-4
- **gpt-3.5-turbo**: Rychlejší, levnější, horší kvalita

### Pro Ollama:
- **llama2:7b**: Dobrý poměr rychlost/kvalita, 4-8GB RAM
- **llama2:13b**: Vyšší kvalita, 8-16GB RAM
- **codellama**: Specializovaný na kód
- **mistral**: Rychlý a efektivní
- **phi-3**: Malý model, rychlý

## 🚦 Monitorování a testování

### Test konfigurace
```bash
# Test importu a konfigurace
python -c "
import os
os.environ['LLM_PROVIDER'] = 'ollama'
from gateway import create_ai_config
config = create_ai_config()
print(f'Provider: {config.provider}, Model: {config.model_name}')
"
```

### Health check
```bash
# Zkontrolujte, zda aplikace běží
curl http://localhost:8080/dwh-assistant/health

# Zkontrolujte informace o tools
curl http://localhost:8080/dwh-assistant/tools
```

## 🔄 Přepínání mezi providery

Můžete rychle přepínat bez restart aplikace změnou .env souboru:

```bash
# Přepnutí na Ollama
sed -i 's/LLM_PROVIDER=openai/LLM_PROVIDER=ollama/' .env

# Restart aplikace
docker-compose restart dwh-assistant
```

## 📊 Porovnání výkonu

| Provider | Rychlost | Kvalita | Náklady | Offline | Hardware nároky |
|----------|----------|---------|---------|---------|-----------------|
| OpenAI   | ⭐⭐⭐⭐⭐    | ⭐⭐⭐⭐⭐   | 💰💰💰   | ❌       | Minimální       |
| Ollama   | ⭐⭐⭐      | ⭐⭐⭐⭐    | 🆓      | ✅       | Vysoké          |

## 🐛 Troubleshooting

### Ollama connection errors
```bash
# Zkontrolujte, zda Ollama běží
curl http://localhost:11434/api/tags

# Zkontrolujte dostupné modely
ollama list
```

### OpenAI API errors
```bash
# Ověřte API klíč
curl -H "Authorization: Bearer $OPENAI_API_KEY" \
  https://api.openai.com/v1/models
```

### Port conflicts
- DWH Assistant: 8080
- Ollama: 11434
- Qdrant: 6333, 8000

Změňte porty v docker-compose.yml nebo environment proměnných podle potřeby.
