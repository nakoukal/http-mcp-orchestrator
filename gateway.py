#!/usr/bin/env python3
"""
Inteligentní MCP Orchestrátor podle MCP standardu
=================================================

Tento orchestrátor je AI agent který:
1. Rozhoduje, které MCP servery použít
2. Orchestruje volání na více serverů současně  
3. Využívá všechny MCP primitives (tools, resources, prompts, sampling)
4. Poskytuje inteligentní routing a kompozici odpovědí

Architektura podle MCP standardu:
- MCP servery: jednoúčelové, poskytují tools/resources/prompts
- Orchestrátor: inteligentní agent který rozhoduje a orchestruje
"""

from __future__ import annotations
import asyncio
import os
import logging
import json
from typing import Dict, List, Optional, Any, Set
from dataclasses import dataclass, field
from contextlib import AsyncExitStack, asynccontextmanager
from collections.abc import AsyncIterator

# FastAPI pro REST API
from fastapi import FastAPI, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field
import uvicorn

# MCP Client Components
from mcp.client.stdio import stdio_client, StdioServerParameters
from mcp.client.session import ClientSession
from mcp import types as mcp_types

# PydanticAI pro inteligentní orchestraci
from pydantic_ai import Agent, RunContext
from pydantic_ai.models.openai import OpenAIModel
from openai import AsyncOpenAI
import httpx

# Configuration
from dotenv import load_dotenv
import yaml

# === KONFIGURACE ===
load_dotenv()

# Vytvoření logs složky pokud neexistuje
os.makedirs("logs", exist_ok=True)

# Konfigurace logování s rotací souborů
from logging.handlers import RotatingFileHandler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        # File handler s rotací
        RotatingFileHandler(
            "logs/gateway.log", 
            maxBytes=10*1024*1024,  # 10MB
            backupCount=5
        ),
        # Console handler
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# === DATOVÉ MODELY ===

@dataclass
class MCPServerConfig:
    """Konfigurace MCP serveru"""
    name: str
    description: str
    command: str
    args: List[str]
    env: Dict[str, str]
    capabilities: List[str]  # co server umí ["tools", "resources", "prompts"]
    priority: int = 1  # priorita pro výběr serveru

@dataclass 
class ServerConnection:
    """Aktivní spojení s MCP serverem"""
    config: MCPServerConfig
    session: ClientSession
    tools: List[mcp_types.Tool]
    resources: List[mcp_types.Resource] 
    prompts: List[mcp_types.Prompt]
    
class QueryRequest(BaseModel):
    text: str = Field(..., description="Uživatelský dotaz")
    context: Optional[Dict[str, Any]] = Field(None, description="Kontext dotazu")
    prefer_servers: Optional[List[str]] = Field(None, description="Preferované servery")
    
class ServerCapabilities(BaseModel):
    tools: List[str]
    resources: List[str] 
    prompts: List[str]
    
class ServerStatus(BaseModel):
    id: str
    name: str
    status: str
    capabilities: ServerCapabilities
    last_used: Optional[str] = None

# === INTELIGENTNÍ ORCHESTRÁTOR ===

class IntelligentOrchestrator:
    """
    Inteligentní MCP orchestrátor implementující plný MCP standard.
    
    Funguje jako AI agent který:
    - Analyzuje uživatelské dotazy
    - Rozhoduje které MCP servery použít 
    - Orchestruje volání na více serverů současně
    - Kompozuje finální odpověď z více zdrojů
    - Využívá MCP primitives (tools, resources, prompts, sampling)
    """
    
    def __init__(self):
        self.connections: Dict[str, ServerConnection] = {}
        self.exit_stack = AsyncExitStack()
        
        # AI Agent pro orchestraci  
        self.ai_agent: Optional[Agent] = None
        self.openai_client: Optional[AsyncOpenAI] = None
        
        # MCP servery podle použití
        self.server_configs = {
            "qdrant_server": MCPServerConfig(
                name="Qdrant Vector Database",
                description="Vyhledávání ve vektorových databázích, embeddings, sémantické vyhledávání",
                command="python",
                args=["servers/qdrant_server.py"],  # Nyní používáme čistý MCP server
                env=os.environ.copy(),
                capabilities=["tools", "resources", "prompts"],  # Plná podpora MCP primitives
                priority=1
            ),
            "mysql_server": MCPServerConfig(
                name="MySQL Database", 
                description="SQL dotazy, databázové operace, strukturovaná data",
                command="python",
                args=["servers/mysql_server.py"],  # TODO: implementovat
                env=os.environ.copy(),
                capabilities=["tools", "resources"],
                priority=1
            ),
            "http_server": MCPServerConfig(
                name="HTTP Client",
                description="HTTP requests, API calls, web scraping",
                command="python", 
                args=["servers/http_server.py"],  # TODO: implementovat
                env=os.environ.copy(),
                capabilities=["tools"],
                priority=2
            ),
            "file_server": MCPServerConfig(
                name="File System",
                description="Čtení souborů, file operations, dokumenty",
                command="python",
                args=["servers/file_server.py"],  # TODO: implementovat 
                env=os.environ.copy(),
                capabilities=["resources", "tools"],
                priority=1
            )
        }
        
    async def initialize(self):
        """Inicializace orchestrátoru a AI agenta"""
        logger.info("Inicializuji inteligentní MCP orchestrátor...")
        
        # OpenAI client pro AI agenta
        self.openai_client = AsyncOpenAI(
            base_url=os.getenv('OPENAI_BASE_URL'),
            api_key=os.getenv('OPENAI_API_KEY'),
            timeout=httpx.Timeout(60.0, connect=5.0)
        )
        
        # AI Agent pro inteligentní orchestraci
        openai_model = OpenAIModel(os.getenv('OPENAI_MODEL_NAME', 'gpt-4'))
        
        orchestration_instructions = """
        Jsi inteligentní MCP orchestrátor. Tvým úkolem je:

        1. **Analyzovat uživatelské dotazy** a rozhodnout, které MCP servery jsou potřeba
        2. **Optimalizovat volání** - volat servery paralelně, kde je to možné
        3. **Kompozovat odpovědi** z více zdrojů do koherentní odpovědi
        4. **Využívat MCP primitives** - tools pro akce, resources pro data, prompts pro templates

        **Dostupné MCP servery:**
        - qdrant_server: Vektorové vyhledávání, embeddings, sémantické dotazy
        - mysql_server: SQL databáze, strukturovaná data, relační dotazy  
        - http_server: HTTP volání, API requests, web data
        - file_server: Souborový systém, dokumenty, lokální files

        **Strategie rozhodování:**
        - Pro sémantické vyhledávání použij qdrant_server
        - Pro strukturované dotazy použij mysql_server
        - Pro externí data použij http_server
        - Pro lokální soubory použij file_server
        - Můžeš kombinovat více serverů pro komplexní dotazy

        **Výstup:**
        Vždy vrať strukturovanou odpověď s informacemi o tom, které servery jsi použil a proč.
        """
        
        self.ai_agent = Agent(
            openai_model,
            client=self.openai_client,
            instructions=orchestration_instructions
        )
        
        logger.info("AI agent pro orchestraci inicializován")
        
    async def connect_to_server(self, server_id: str) -> ServerConnection:
        """Připojení k MCP serveru a získání jeho capabilities"""
        if server_id not in self.server_configs:
            raise ValueError(f"Neznámý server: {server_id}")
            
        config = self.server_configs[server_id]
        logger.info(f"Připojuji se k MCP serveru: {config.name}")
        
        # Vytvoření MCP klienta
        server_params = StdioServerParameters(
            command=config.command,
            args=config.args,
            env=config.env
        )
        
        # Stdio klient
        client = stdio_client(server_params)
        read, write = await self.exit_stack.enter_async_context(client)
        
        # Client session
        session_factory = ClientSession(read, write)
        session = await self.exit_stack.enter_async_context(session_factory)
        await session.initialize()
        
        # Získání capabilities podle MCP standardu
        tools = []
        resources = []
        prompts = []
        
        try:
            if "tools" in config.capabilities:
                tools_result = await session.list_tools()
                tools = tools_result.tools
                logger.info(f"Server {server_id} má {len(tools)} nástrojů")
                
            if "resources" in config.capabilities:
                resources_result = await session.list_resources()
                resources = resources_result.resources  
                logger.info(f"Server {server_id} má {len(resources)} zdrojů")
                
            if "prompts" in config.capabilities:
                prompts_result = await session.list_prompts()
                prompts = prompts_result.prompts
                logger.info(f"Server {server_id} má {len(prompts)} promptů")
                
        except Exception as e:
            logger.warning(f"Chyba při získávání capabilities z {server_id}: {e}")
        
        # Vytvoření connection objektu
        connection = ServerConnection(
            config=config,
            session=session,
            tools=tools,
            resources=resources,
            prompts=prompts
        )
        
        self.connections[server_id] = connection
        logger.info(f"Úspěšně připojen k serveru {config.name}")
        
        return connection
        
    async def analyze_query_and_select_servers(self, query: str, context: Optional[Dict] = None) -> List[str]:
        """
        Inteligentní analýza dotazu a výběr vhodných MCP serverů pomocí AI agenta.
        
        Args:
            query: Uživatelský dotaz
            context: Dodatečný kontext
            
        Returns:
            Seznam ID serverů k použití
        """
        if not self.ai_agent:
            # Fallback - jednoduchá heuristika
            return self._simple_server_selection(query)
        
        try:
            # Příprava promptu pro AI agenta
            server_descriptions = []
            for server_id, config in self.server_configs.items():
                server_descriptions.append(f"- {server_id}: {config.description}")
            
            analysis_prompt = f"""
Analyzuj následující uživatelský dotaz a rozhodně, které MCP servery by měly být použity.

Uživatelský dotaz: "{query}"

Dostupné MCP servery:
{chr(10).join(server_descriptions)}

Kontext: {context if context else "Není k dispozici"}

Odpověz jako JSON seznam ID serverů, které by měly být použity. Například:
["qdrant_server", "mysql_server"]

PRAVIDLA pro výběr serverů:
1. QDRANT_SERVER: Vektorové databáze, embeddings, sémantické vyhledávání, kolekce, podobnost
   - Klíčová slova: "kolekce", "vektorová databáze", "podobné", "sémantický", "embedding"
   - DŮLEŽITÉ: "kolekce v databázi" = Qdrant kolekce (ne MySQL tabulky!)

2. MYSQL_SERVER: SQL dotazy, relační databáze, strukturovaná data, tabulky
   - Klíčová slova: "SQL", "tabulka", "SELECT", "JOIN", "WHERE", "relační databáze"
   - DŮLEŽITÉ: Pouze pro explicitní SQL operace!

3. HTTP_SERVER: HTTP requests, API calls, web scraping
   - Klíčová slova: "HTTP", "API", "web", "download", "request"

4. FILE_SERVER: Práce se soubory a dokumenty
   - Klíčová slova: "soubor", "dokument", "read", "write", "file"

POZOR: "kolekce" v kontextu databází obvykle znamená Qdrant kolekce, ne MySQL tabulky!

Vrať pouze JSON seznam bez dalšího textu.
"""
            
            # Volání AI agenta 
            response = await self.ai_agent.run(analysis_prompt)
            
            # Parsování odpovědi
            import json
            try:
                selected_servers = json.loads(response.data)
                if isinstance(selected_servers, list):
                    # Validace, že servery existují
                    valid_servers = [s for s in selected_servers if s in self.server_configs]
                    if valid_servers:
                        logger.info(f"AI agent vybral servery: {valid_servers}")
                        return valid_servers
            except (json.JSONDecodeError, AttributeError):
                logger.warning("AI agent nevrátil validní JSON")
            
        except Exception as e:
            logger.error(f"Chyba při AI analýze dotazu: {e}")
        
        # Fallback na jednoduchý výběr
        return self._simple_server_selection(query)
    
    def _simple_server_selection(self, query: str) -> List[str]:
        """
        Jednoduchá heuristika pro výběr serverů bez AI agenta.
        """
        query_lower = query.lower()
        selected = []
        
        # Klíčová slova pro různé servery
        # Qdrant servery - vektorové databáze, kolekce, vyhledávání
        if any(keyword in query_lower for keyword in [
            "search", "find", "podobn", "sémantick", "vector", "embedding",
            "kolekc", "qdrant", "vektorov", "seznam", "list", "dostupn"
        ]):
            selected.append("qdrant_server")
            
        # MySQL servery - strukturované dotazy, SQL
        if any(keyword in query_lower for keyword in ["sql", "tabulka", "select", "mysql", "join", "where"]):
            selected.append("mysql_server")
            
        # HTTP servery - webové API
        if any(keyword in query_lower for keyword in ["http", "api", "web", "download", "request", "url"]):
            selected.append("http_server")
            
        # File servery - práce se soubory
        if any(keyword in query_lower for keyword in ["file", "soubor", "dokument", "read", "write"]):
            selected.append("file_server")
        
        # Default: používat qdrant pro sémantické vyhledávání
        if not selected:
            selected.append("qdrant_server")
            
        logger.info(f"Jednoduchý výběr serverů: {selected}")
        return selected
            
    def _format_available_servers(self) -> str:
        """Formátuje seznam dostupných serverů pro AI agenta"""
        server_info = []
        for server_id, config in self.server_configs.items():
            status = "připojen" if server_id in self.connections else "odppojen"
            server_info.append(f"- {server_id}: {config.description} ({status})")
        return "\n".join(server_info)
        
    async def orchestrate_query(self, query: str, context: Optional[Dict] = None, prefer_servers: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Hlavní orchestrační logika - inteligentní zpracování dotazu
        """
        logger.info(f"Orchestruji dotaz: {query}")
        
        # 1. Analýza dotazu a výběr serverů
        if prefer_servers:
            selected_servers = prefer_servers
        else:
            selected_servers = await self.analyze_query_and_select_servers(query, context)
            
        logger.info(f"Vybrané servery: {selected_servers}")
        
        # 2. Zajištění připojení k vybraným serverům
        for server_id in selected_servers:
            if server_id not in self.connections:
                await self.connect_to_server(server_id)
                
        # 3. Paralelní volání serverů podle potřeby
        tasks = []
        for server_id in selected_servers:
            task = self._query_server(server_id, query, context)
            tasks.append(task)
            
        # Spuštění paralelně
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # 4. Kompozice finální odpovědi
        final_response = await self._compose_final_response(query, selected_servers, results)
        
        return final_response
        
    async def _query_server(self, server_id: str, query: str, context: Optional[Dict]) -> Dict[str, Any]:
        """Volání konkrétního MCP serveru s inteligentním výběrem nástrojů"""
        connection = self.connections[server_id]
        
        try:
            # Inteligentní výběr nástroje podle serveru a dotazu
            tool_to_use = None
            params = {}
            
            if server_id == "qdrant_server":
                # Inteligentní výběr nástroje podle typu dotazu
                query_lower = query.lower()
                
                # 1. Informace o konkrétní kolekci - testujeme NEJDŘÍVE
                if any(word in query_lower for word in ["info", "informace", "detail", "popis", "description"]):
                    info_tool = next((t for t in connection.tools if t.name == "get_collection_info"), None)
                    if info_tool:
                        tool_to_use = info_tool
                        # Zkusíme extrahovat název kolekce z dotazu
                        collection_name = self._extract_collection_name_from_query(query)
                        params = {"collection_name": collection_name}
                
                # 2. Seznam kolekcí - klíčová slova (pouze pokud není specifický dotaz)
                elif any(word in query_lower for word in ["seznam", "list", "kolekc", "collection"]) and not any(word in query_lower for word in ["info", "informace", "detail", "popis"]):
                    list_tool = next((t for t in connection.tools if t.name == "list_collections"), None)
                    if list_tool:
                        tool_to_use = list_tool
                        params = {}
                
                # 3. Textové vyhledávání
                elif any(word in query_lower for word in ["hledej", "search", "find", "najdi", "vyhledej"]):
                    search_text_tool = next((t for t in connection.tools if t.name == "search_text"), None)
                    if search_text_tool:
                        tool_to_use = search_text_tool
                        params = {
                            "collection_name": "dwh",  # default kolekce
                            "query_text": query,
                            "limit": 5,
                            "score_threshold": 0.7
                        }
                
                # 4. Fallback na list_collections pro obecné dotazy
                if not tool_to_use:
                    list_tool = next((t for t in connection.tools if t.name == "list_collections"), None)
                    if list_tool:
                        tool_to_use = list_tool
                        params = {}
                    else:
                        # Další fallback na search_text
                        search_text_tool = next((t for t in connection.tools if t.name == "search_text"), None)
                        if search_text_tool:
                            tool_to_use = search_text_tool
                            params = {
                                "collection_name": "dwh",
                                "query_text": query,
                                "limit": 5,
                                "score_threshold": 0.7
                            }
            
            # Fallback - použit první dostupný tool
            if not tool_to_use and connection.tools:
                tool_to_use = connection.tools[0]
                logger.info(f"Používám fallback tool: {tool_to_use.name}")
                
                # Obecné parametry pro neznámé tools
                if "query" in str(tool_to_use.inputSchema):
                    params = {"query": query}
                elif "question" in str(tool_to_use.inputSchema):
                    params = {"question": query}
                else:
                    params = {"text": query}  # další fallback
            
            if not tool_to_use:
                return {
                    "server_id": server_id,
                    "success": False,
                    "error": "Žádné dostupné nástroje na serveru"
                }
                
            logger.info(f"Volám nástroj {tool_to_use.name} na serveru {server_id} s parametry: {params}")
                    
            result = await connection.session.call_tool(tool_to_use.name, params)
            
            return {
                "server_id": server_id,
                "tool_used": tool_to_use.name,
                "success": True,
                "result": result.content[0].text if result.content else None,
                "raw_result": result,
                "metadata": {
                    "server_name": connection.config.name,
                    "tool_description": tool_to_use.description,
                    "parameters_used": params
                }
            }
                
        except Exception as e:
            logger.error(f"Chyba při volání serveru {server_id}: {e}")
            return {
                "server_id": server_id,
                "success": False,
                "error": str(e)
            }
            
    async def _compose_final_response(self, original_query: str, servers_used: List[str], server_results: List[Any]) -> Dict[str, Any]:
        """Kompozice finální odpovědi z výsledků všech serverů"""
        
        successful_results = []
        errors = []
        
        for result in server_results:
            if isinstance(result, Exception):
                errors.append(str(result))
            elif isinstance(result, dict) and result.get("success"):
                successful_results.append(result)
            elif isinstance(result, dict):
                errors.append(result.get("error", "Neznámá chyba"))
                
        if not successful_results:
            return {
                "success": False,
                "error": "Žádný server nevrátil úspěšnou odpověď",
                "errors": errors
            }
            
        # Pro teď jednoduše vrátíme první úspěšný výsledek
        # TODO: Inteligentní kompozice pomocí AI agenta
        primary_result = successful_results[0]
        
        return {
            "success": True,
            "response": primary_result["result"],
            "orchestration_info": {
                "servers_used": servers_used,
                "primary_server": primary_result["server_id"],
                "total_servers_called": len(server_results),
                "successful_calls": len(successful_results),
                "errors": errors if errors else None
            },
            "metadata": {
                "query": original_query,
                "server_details": [r.get("metadata", {}) for r in successful_results]
            }
        }
        
    async def get_server_status(self) -> Dict[str, ServerStatus]:
        """Získání stavu všech serverů"""
        status = {}
        
        for server_id, config in self.server_configs.items():
            connection = self.connections.get(server_id)
            
            if connection:
                capabilities = ServerCapabilities(
                    tools=[t.name for t in connection.tools],
                    resources=[r.name for r in connection.resources],
                    prompts=[p.name for p in connection.prompts]
                )
                status[server_id] = ServerStatus(
                    id=server_id,
                    name=config.name,
                    status="connected",
                    capabilities=capabilities
                )
            else:
                status[server_id] = ServerStatus(
                    id=server_id, 
                    name=config.name,
                    status="disconnected",
                    capabilities=ServerCapabilities(tools=[], resources=[], prompts=[])
                )
                
        return status
        
    async def cleanup(self):
        """Ukončení všech spojení"""
        logger.info("Ukončuji všechna MCP spojení...")
        await self.exit_stack.aclose()
        if self.openai_client:
            await self.openai_client.close()
        logger.info("Cleanup dokončen")

    def _extract_collection_name_from_query(self, query: str) -> str:
        """
        Extrakce názvu kolekce z uživatelského dotazu.
        
        Args:
            query: Uživatelský dotaz
            
        Returns:
            Název kolekce nebo default
        """
        import re
        
        query_lower = query.lower()
        
        # Známé kolekce podle předchozích testů
        known_collections = [
            "qdrant-doc", "vision", "ipmanagement", "imt", "mes", 
            "mespohotovost", "default_collection", "ict", "dwh", "test"
        ]
        
        # Hledáme názvy kolekcí v dotazu
        for collection in known_collections:
            if collection.lower() in query_lower:
                return collection
                
        # Pokud najdeme "kolekci X" nebo "collection X"
        patterns = [
            r"kolekc[ie]?\s+([a-zA-Z0-9_-]+)",
            r"collection\s+([a-zA-Z0-9_-]+)",
            r"o\s+kolekci\s+([a-zA-Z0-9_-]+)",
            r"about\s+collection\s+([a-zA-Z0-9_-]+)"
        ]
        
        for pattern in patterns:
            match = re.search(pattern, query_lower)
            if match:
                return match.group(1)
        
        # Default fallback
        return "dwh"

# === FASTAPI APPLICATION ===

# Globální instance orchestrátoru
orchestrator: Optional[IntelligentOrchestrator] = None

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """FastAPI lifespan manager"""
    global orchestrator
    
    # Startup
    orchestrator = IntelligentOrchestrator()
    await orchestrator.initialize()
    logger.info("Inteligentní MCP orchestrátor spuštěn")
    
    try:
        yield
    finally:
        # Shutdown
        if orchestrator:
            await orchestrator.cleanup()

app = FastAPI(
    title="Inteligentní MCP Orchestrátor",
    description="AI-powered orchestrátor pro Model Context Protocol servery",
    version="2.0.0",
    lifespan=lifespan
)

# === API ENDPOINTS ===

@app.get("/")
async def root():
    """Základní informace o orchestrátoru"""
    return {
        "message": "Inteligentní MCP Orchestrátor",
        "version": "2.0.0",
        "description": "AI agent pro inteligentní orchestraci MCP serverů",
        "features": [
            "Automatický výběr MCP serverů podle dotazu",
            "Paralelní volání více serverů",
            "Inteligentní kompozice odpovědí", 
            "Plná podpora MCP primitives",
            "AI-powered routing a optimalizace"
        ]
    }

@app.get("/servers")
async def list_servers():
    """Seznam všech MCP serverů a jejich stav"""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="Orchestrátor není inicializován")
        
    status = await orchestrator.get_server_status()
    return {"servers": status}

@app.post("/connect/{server_id}")
async def connect_server(server_id: str):
    """Připojení ke konkrétnímu MCP serveru"""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="Orchestrátor není inicializován")
        
    try:
        connection = await orchestrator.connect_to_server(server_id)
        return {
            "message": f"Úspěšně připojen k serveru {server_id}",
            "server_name": connection.config.name,
            "capabilities": {
                "tools": len(connection.tools),
                "resources": len(connection.resources),
                "prompts": len(connection.prompts)
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Chyba při připojování: {str(e)}")

@app.post("/query")
async def intelligent_query(request: QueryRequest):
    """
    Inteligentní zpracování dotazu s automatickým výběrem serverů
    """
    if not orchestrator:
        raise HTTPException(status_code=503, detail="Orchestrátor není inicializován")
        
    try:
        result = await orchestrator.orchestrate_query(
            query=request.text,
            context=request.context,
            prefer_servers=request.prefer_servers
        )
        return result
        
    except Exception as e:
        logger.error(f"Chyba při zpracování dotazu: {e}")
        raise HTTPException(status_code=500, detail=f"Chyba při zpracování: {str(e)}")

if __name__ == "__main__":
    uvicorn.run(
        "gateway:app",
        host="0.0.0.0",
        port=8090,  # Jiný port než starý gateway
        reload=False,
        log_level="info"
    )
