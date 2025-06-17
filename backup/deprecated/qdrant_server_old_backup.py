from __future__ import annotations as _annotations
import os
import asyncio
import signal
import sys
from dataclasses import dataclass, field
import logging
from typing import List, Optional, Any, AsyncIterator
from mcp.server.fastmcp import FastMCP
# from mcp.server.fastmcp.tool import ToolContext # Odstraněno - tento modul neexistuje
import httpx
from openai import AsyncOpenAI
from qdrant_client import AsyncQdrantClient
from pydantic_ai import RunContext, Agent
from pydantic_ai.models.openai import OpenAIModel
from dotenv import load_dotenv
from contextlib import asynccontextmanager # Added for lifespan management
import yaml

try:
    with open("config.yaml", "r") as f:
        config = yaml.safe_load(f)
    llm_system_message = config["llm_system_message"]
except FileNotFoundError:
    # Zkusíme relativní cestu z adresáře servers
    with open("../config.yaml", "r") as f:
        config = yaml.safe_load(f)
    llm_system_message = config["llm_system_message"]

# --- KONFIGURACE A LOGOVÁNÍ ---
load_dotenv()

api_key = os.getenv('OPENAI_API_KEY')
base_url = os.getenv('OPENAI_BASE_URL')
model_name = os.getenv('OPENAI_MODEL_NAME')
embedding_model_name = os.getenv('EMBEDDING_API_MODEL')
qdrant_url = os.getenv('QDRANT_URL')
qdrant_api_key = os.getenv('QDRANT_API_KEY')

debug_mode = os.getenv('DEBUG_MODE', 'false').lower() == 'true'

logging.basicConfig(
    level=logging.DEBUG if debug_mode else logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stderr)],
)
logger = logging.getLogger(__name__)

if not qdrant_url:
    logger.error("Chybí QDRANT_URL v .env souboru nebo proměnných prostředí. Qdrant nástroje nebudou fungovat.") # Removed file=sys.stderr for consistency
    sys.exit(1)

# server = FastMCP(\'PydanticAI Server\') # Will be initialized later with lifespan

# --- DEFINICE DATATŘÍDY DEPS A LIFESPAN CONTEXTU ---
@dataclass
class AppLifespanContext:
    """Kontext pro lifespan management obsahující sdílené klienty."""
    openai_client: AsyncOpenAI
    qdrant_client: AsyncQdrantClient
    embedding_model_name: str
    server_agent: Agent # Agent bude také součástí lifespan kontextu

# Původní Deps může být zjednodušeno nebo odstraněno, pokud AppLifespanContext pokrývá vše
@dataclass
class ToolDeps: # Přejmenováno z Deps, aby se předešlo konfliktu a bylo jasnější použití
    """Datová třída pro závislosti specificky předávané nástrojům z lifespan kontextu."""
    openai: AsyncOpenAI
    qdrant_client: AsyncQdrantClient # Qdrant klient bude spravován lifespanem
    embedding_model_name: str
    agent: Agent # Agent bude také součástí lifespan kontextu

# --- MCP SERVER A LIFESPAN MANAGEMENT ---
@asynccontextmanager
async def app_lifespan(server: FastMCP) -> AsyncIterator[dict]:
    """Spravuje životní cyklus aplikace, inicializuje a uvolňuje klienty."""
    logger.info("Inicializace lifespan manažeru...")
    
    # Inicializace OpenAI klienta
    current_openai_client = AsyncOpenAI(
        base_url=base_url,
        api_key=api_key,
        timeout=httpx.Timeout(60.0, connect=5.0)
    )
    logger.info("OpenAI klient inicializován.")

    # Inicializace Qdrant klienta
    current_qdrant_client = None
    try:
        current_qdrant_client = AsyncQdrantClient(url=qdrant_url, api_key=qdrant_api_key, prefer_grpc=False)
        await current_qdrant_client.get_collections() # Test připojení
        logger.info("Připojení k Qdrantu úspěšné a Qdrant klient inicializován.")
    except Exception as e:
        logger.error(f"Nepodařilo se připojit k Qdrantu během inicializace: {e}", exc_info=True)
        # Pokud se Qdrant nepodaří inicializovat, můžeme buď vyvolat chybu a ukončit server,
        # nebo pokračovat bez Qdrant funkcionality (záleží na požadavcích).
        # Prozatím vyvoláme chybu, protože Qdrant je klíčový.
        await current_openai_client.close() # Uklidíme OpenAI klienta před ukončením
        raise RuntimeError(f"Kritická chyba: Nelze se připojit k Qdrantu při startu serveru: {e}") from e

    # Inicializace Agenta
    openai_model_config = OpenAIModel(model_name)
    current_server_agent = Agent(openai_model_config, client=current_openai_client, instructions=llm_system_message)
    logger.info("PydanticAI Agent inicializován.")

    # Načtení nástrojů pro agenta (pokud jsou v samostatných modulech)
    # Důležité: Nástroje pro PydanticAI agenta jsou jiné než MCP nástroje.
    # Zde se ujistíme, že modul qdrant_tools je importován, aby se jeho nástroje registrovaly v PydanticAI agentovi.
    try:
        import sys
        sys.path.append('..')  # Přidáme parent directory do Python path
        import tools.qdrant_tools
        logger.info("Nástroje z tools.qdrant_tools načteny pro PydanticAI agenta.")
    except ImportError as e:
        logger.warning(f"Nepodařilo se importovat tools.qdrant_tools: {e}. Qdrant nástroje pro agenta nemusí být dostupné.")

    context = {
        "openai_client": current_openai_client,
        "qdrant_client": current_qdrant_client,
        "embedding_model_name": str(embedding_model_name),
        "server_agent": current_server_agent
    }
    
    try:
        yield context
    finally:
        logger.info("Ukončování lifespan manažeru a uvolňování zdrojů...")
        if current_qdrant_client:
            await current_qdrant_client.close()
            logger.info("Qdrant klient uzavřen.")
        await current_openai_client.close()
        logger.info("OpenAI klient uzavřen.")

# Inicializace MCP serveru s lifespan manažerem
server = FastMCP(name='QdrantMCPServer', lifespan=app_lifespan)

# --- ODSTRANĚNÍ STARÉ INICIALIZACE KLIENTŮ A AGENTA ---
# openai_client = AsyncOpenAI(...) # Nahrazeno lifespanem
# openai_model_config = OpenAIModel(model_name) # Nahrazeno lifespanem
# server_agent = Agent(...) # Nahrazeno lifespanem

# Import nástrojů po inicializaci agenta
# import tools.qdrant_tools # Přesunuto do lifespanu, aby bylo jasné, že je to pro PydanticAI agenta

# --- ODSTRANĚNÍ FUNKCE get_rag_deps ---
# async def get_rag_deps() -> Deps: # Nahrazeno lifespanem
#     ...

# --- HLAVNÍ RAG LOGIKA JAKO MCP NÁSTROJ ---
@server.tool()
async def process_query(question: str) -> dict:
    """
    Zpracuje uživatelský dotaz pomocí PydanticAI agenta a Qdrant nástrojů.
    Dotaz je předán agentovi, který může využít dostupné nástroje (např. pro vyhledávání v Qdrantu)
    k nalezení relevantních informací a sestavení odpovědi.
    """
    logger.info(f"MCP nástroj 'process_query' obdržel dotaz: '{question}'")
    
    # Získání lifespan kontextu podle MCP dokumentace
    try:
        ctx = server.get_context()
        lifespan_ctx = ctx.request_context.lifespan_context
    except Exception as e:
        logger.error(f"Nelze získat lifespan kontext: {e}")
        raise RuntimeError(f"Lifespan kontext není dostupný: {e}") from e
    
    # Vytvoření ToolDeps pro PydanticAI agenta z lifespan kontextu
    agent_deps = ToolDeps(
        openai=lifespan_ctx["openai_client"],
        qdrant_client=lifespan_ctx["qdrant_client"],
        embedding_model_name=lifespan_ctx["embedding_model_name"],
        agent=lifespan_ctx["server_agent"]
    )

    try:
        # Načtení systémové zprávy (z YAML nebo .env) - dynamická část pro každý dotaz
        dynamic_system_message = llm_system_message.replace("{{QUERY}}", question)
        
        logger.debug(f"Instrukce agenta pro aktuální běh: {dynamic_system_message!r}")
        
        # Použití server_agent z lifespan kontextu
        answer_object = await lifespan_ctx["server_agent"].run(
            question,
            deps=agent_deps, # Předání závislostí pro nástroje PydanticAI agenta
            instructions=dynamic_system_message
        )
        
        logger.info("Odpověď od LLM:")
        logger.info(answer_object.output)

        sources_for_response: List[dict] = []
        
        if answer_object.usage and hasattr(answer_object.usage, 'tool_calls') and answer_object.usage.tool_calls:
            for tool_call in answer_object.usage.tool_calls:
                tool_name = tool_call.tool_name
                source_desc = f"Použit nástroj: {tool_name}"
                source_url = "N/A"
                source_page = "N/A"
                images = []

                if tool_name == "search_qdrant_collection":
                    collection_name = tool_call.args.get("collection_name", "dwh")
                    source_desc = f"Vyhledáno v Qdrant kolekci: {collection_name}"
                    try:
                        result = tool_call.result
                        if isinstance(result, dict) and "metadata" in result:
                            metadata = result["metadata"]
                            if "links" in metadata:
                                source_url = metadata["links"][0] if metadata["links"] else "N/A"
                            if "image_links" in metadata:
                                images = [
                                    {"url": img["url"], "description": img["alt_text"]}
                                    for img in metadata["image_links"]
                                    if img.get("type") == "image"
                                ]
                    except Exception as e:
                        logger.warning(f"Chyba při zpracování metadat z Qdrant: {e}")

                logger.debug(f"LLM volal nástroj {tool_call.tool_name} s argumenty: {tool_call.args}")
                logger.debug(f"Výsledek volání nástroje (prvních 200 znaků): {str(tool_call.result)[:200]}")

                sources_for_response.append({
                    "document": source_desc,
                    "page": source_page,
                    "url": source_url,
                    "images": images
                })
        else:
            logger.info("LLM nevolal žádný nástroj nebo tool_calls nejsou k dispozici.")
        
        output = answer_object.output
        if sources_for_response and sources_for_response[0]["images"]:
            for img in sources_for_response[0]["images"]:
                image_md = f"\\n\\n![{img['description']}]({img['url']})"
                output += image_md
        
        return {
            "output": output,
            "sources": sources_for_response
        }
        
    except Exception as e:
        logger.error(f"Chyba v MCP nástroji 'process_query': {e}", exc_info=True)
        # V MCP je lepší vrátit chybovou strukturu, pokud je to možné,
        # nebo nechat výjimku propagovat, aby ji MCP server mohl zpracovat.
        # Prozatím necháme výjimku propagovat.
        raise
    # finally:
        # Uzavření qdrant_client je nyní řešeno v lifespan manažeru
        # if deps and deps.qdrant_client: # deps je nyní agent_deps
        #     pass # Neuzavíráme zde, spravuje to lifespan

if __name__ == '__main__':
    # Odebrání argumentů --query a --server, protože MCP server se spouští přímo
    logger.info("Spouštím Qdrant MCP server...")
    
    # Přidání správce signálu pro korektní ukončení
    # (FastMCP by to měl řešit interně, ale pro jistotu)
    def handle_sigint(sig, frame):
        logger.info("Přijat signál SIGINT. Ukončuji server...")
        # Zde bychom mohli explicitně volat server.shutdown() nebo podobnou metodu,
        # ale FastMCP by měl při ukončení procesu korektně spustit lifespan cleanup.
        sys.exit(0)
    
    signal.signal(signal.SIGINT, handle_sigint)
    signal.signal(signal.SIGTERM, handle_sigint) # Přidáno pro SIGTERM
    
    try:
        server.run() # Spustí MCP server (např. přes stdio nebo jiný nakonfigurovaný transport)
    except RuntimeError as e: # Zachytáváme RuntimeError z lifespanu
        logger.error(f"Kritická chyba při spuštění nebo běhu serveru: {e}", exc_info=True)
        sys.exit(1)
    except Exception as e:
        logger.error(f"Neočekávaná chyba při spuštění serveru: {e}", exc_info=True)
        sys.exit(1)
    finally:
        logger.info("Qdrant MCP server byl ukončen.")

# Odebrání staré funkce run_agent_with_tools, protože její logika je nyní v process_query
# async def run_agent_with_tools(question: str) -> dict:
# ...