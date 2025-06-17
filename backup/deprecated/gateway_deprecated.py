from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import os
import asyncio
import logging
import uvicorn
from typing import List, Dict, Any, Optional
from contextlib import AsyncExitStack, asynccontextmanager
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

# Konfigurace logování
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

# Seznam MCP serverů
MCP_SERVERS = {
    "qdrant_server": {
        "name": "Qdrant Vector Database Server",
        "command": "python",
        "args": ["servers/qdrant_server.py"],
        "env": os.environ.copy(),
        "description": "MCP server pro vyhledávání ve vektorových databázích Qdrant",
        "tools": ["process_query"]
    },
    # Můžete přidat další servery podle potřeby
}

# Globální proměnné pro uchování stavu
server_tools = {}  # Uložiště pro nástroje podle serverů

# Přepínač mezi simulací a reálnými spojeními
USE_REAL_CONNECTION = True  # Změněno na True pro testování reálného spojení

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager pro FastAPI aplikaci."""
    global server_tools
    
    # Setup - spouští se před startem aplikace
    logger.info("Inicializuji MCP Gateway...")
    
    try:
        # V reálném režimu neinicializujeme automaticky žádné servery
        # Uživatel si musí explicitně zavolat /connect/{server_id}
        if not USE_REAL_CONNECTION:
            # Pouze v simulovaném režimu vytvoříme výchozí spojení
            default_server_id = list(MCP_SERVERS.keys())[0] if MCP_SERVERS else None
            
            if default_server_id:
                logger.info(f"Vytvářím simulované spojení s MCP serverem '{default_server_id}'")
                server_config = MCP_SERVERS[default_server_id]
                
                # Vytvoříme simulované nástroje
                simulated_tools = []
                for tool_name in server_config["tools"]:
                    simulated_tools.append(type('Tool', (), {
                        'name': tool_name,
                        'description': f"Simulovaný nástroj {tool_name}",
                        'parameters': {"search_query": "string"}
                    }))
                
                server_tools[default_server_id] = simulated_tools
                logger.info(f"Simulované spojení s MCP serverem '{default_server_id}' vytvořeno")
        else:
            logger.info("Reálný režim: žádné servery nebudou připojeny automaticky. Použijte /connect/{server_id}")
        
        yield
    finally:
        # Cleanup - spouští se při ukončení aplikace
        logger.info("Ukončuji MCP Gateway a všechna spojení...")
        
        # Ukončíme spojení pomocí SessionManager
        await session_manager.close()
        server_tools.clear()
        
        logger.info("MCP Gateway ukončena.")

async def initialize_connection(server_id: str):
    """Inicializuje spojení s MCP serverem."""
    global global_session, global_exit_stack, server_tools
    
    if server_id not in MCP_SERVERS:
        raise ValueError(f"MCP server '{server_id}' nebyl nalezen")
    
    # Získáme konfiguraci serveru
    server_config = MCP_SERVERS[server_id]
    
    try:
        logger.info(f"Vytvářím spojení s MCP serverem '{server_id}'")
        
        # Vytvoříme parametry pro server
        server_params = StdioServerParameters(
            command=server_config["command"],
            args=server_config["args"],
            env=server_config["env"]
        )
        
        # Vytvoříme read/write streamy
        client = stdio_client(server_params)
        read, write = await global_exit_stack.enter_async_context(client)
        
        # Vytvoříme session a přidáme ji do exit stacku
        session_factory = ClientSession(read, write)
        session = await global_exit_stack.enter_async_context(session_factory)
        
        # Inicializujeme session
        await session.initialize()
        
        # Získáme seznam nástrojů
        tools = await session.list_tools()
        
        # Uložíme session a nástroje
        global_session = session
        server_tools[server_id] = tools
        
        logger.info(f"Spojení s MCP serverem '{server_id}' vytvořeno, nalezeno {len(tools)} nástrojů")
        
        return session, tools
    
    except Exception as e:
        logger.error(f"Chyba při vytváření spojení s MCP serverem '{server_id}': {e}")
        # V případě chyby zkusíme uklidit resources
        if global_exit_stack:
            await global_exit_stack.aclose()
            global_exit_stack = AsyncExitStack()
        global_session = None
        if server_id in server_tools:
            del server_tools[server_id]
        raise

# Třída SessionManager pro správu jedné instance ClientSession
class SessionManager:
    """Třída pro správu jedné globální instance ClientSession."""
    def __init__(self):
        self.session = None
        self.exit_stack = None
        self.connected_servers = set()
        self.initialized = False
    
    async def get_or_create_session(self, server_id):
        """Vrátí existující session nebo vytvoří novou pro daný server."""
        # Pokud session již existuje, vrátíme ji
        if self.initialized and self.session:
            return self.session
        
        # Vytvoříme novou session
        if server_id not in MCP_SERVERS:
            raise ValueError(f"MCP server '{server_id}' nebyl nalezen")
        
        # Vytvoříme exit stack, pokud neexistuje
        if not self.exit_stack:
            self.exit_stack = AsyncExitStack()
        
        # Získáme konfiguraci serveru
        server_config = MCP_SERVERS[server_id]
        
        # Vytvoříme parametry pro server
        server_params = StdioServerParameters(
            command=server_config["command"],
            args=server_config["args"],
            env=server_config["env"]
        )
        
        try:
            # Vytvoříme read/write streamy
            client = stdio_client(server_params)
            read, write = await self.exit_stack.enter_async_context(client)
            
            # Vytvoříme a inicializujeme session
            session_factory = ClientSession(read, write)
            self.session = await self.exit_stack.enter_async_context(session_factory)
            await self.session.initialize()
            
            # Označíme jako inicializovanou
            self.initialized = True
            self.connected_servers.add(server_id)
            
            return self.session
        except Exception as e:
            logger.error(f"Chyba při vytváření session pro server '{server_id}': {e}")
            # Uvolníme zdroje v případě chyby
            if self.exit_stack:
                await self.exit_stack.aclose()
                self.exit_stack = AsyncExitStack()
            self.session = None
            self.initialized = False
            raise
    
    async def close(self):
        """Uzavře session a uvolní zdroje."""
        if self.exit_stack:
            await self.exit_stack.aclose()
            self.exit_stack = AsyncExitStack()
        self.session = None
        self.initialized = False
        self.connected_servers.clear()

# Globální instance SessionManager
session_manager = SessionManager()

# FastAPI app
app = FastAPI(
    title="MCP Gateway API (Single Session)",
    description="API brána pro přístup k MCP serverům s jednou sdílenou session",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS nastavení
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Modely pro API
class QueryRequest(BaseModel):
    text: str = Field(..., description="Dotaz pro MCP server")
    server_id: str = Field(..., description="Identifikátor MCP serveru")
    tool_name: Optional[str] = Field(None, description="Volitelný název nástroje, který se má použít")
    tool_params: Optional[Dict[str, Any]] = Field(None, description="Volitelné parametry nástroje")

class ToolInfo(BaseModel):
    name: str
    description: str
    inputSchema: Dict[str, Any]

class ServerInfo(BaseModel):
    id: str
    name: str
    description: str
    tools: List[ToolInfo]
    status: str

# Funkce pro získání aktivní session
async def get_active_session():
    """Vrátí aktivní MCP session nebo vyhodí výjimku."""
    # V této verzi simulujeme session
    # Později, až bude problém s MCP knihovnou vyřešen, 
    # tato funkce bude kontrolovat global_session
    return None

# Endpoints
@app.get("/")
async def root():
    """Základní informace o API."""
    connected_servers = list(server_tools.keys()) if server_tools else []
    
    # Přidáme informaci o tom, zda je potřeba explicitní připojení
    connection_info = {
        "automatic_connection": not USE_REAL_CONNECTION,
        "requires_explicit_connect": USE_REAL_CONNECTION,
        "instruction": "/connect/{server_id} musí být zavolán před použitím /query" if USE_REAL_CONNECTION else "Servery jsou připojeny automaticky"
    }
    
    return {
        "message": "MCP Gateway API (Single Session)",
        "version": "1.0.0",
        "mode": "Reálné spojení" if USE_REAL_CONNECTION else "Simulovaný režim",
        "connected_servers": connected_servers,
        "connection_info": connection_info
    }

@app.get("/servers", response_model=List[ServerInfo])
async def list_servers():
    """Získá seznam dostupných MCP serverů."""
    servers = []
    
    for server_id, config in MCP_SERVERS.items():
        tools_list = []
        status = "offline"
        
        # Pokud máme uložené nástroje pro tento server, je online
        if server_id in server_tools:
            status = "online"
            for tool in server_tools[server_id]:
                tools_list.append({
                    "name": tool.name,
                    "description": tool.description,
                    "inputSchema": tool.inputSchema
                })
        
        servers.append({
            "id": server_id,
            "name": config["name"],
            "description": config["description"],
            "tools": tools_list,
            "status": status
        })
    
    return servers

@app.post("/connect/{server_id}")
async def connect_server(server_id: str):
    """Připojí se k jinému MCP serveru."""
    global server_tools
    
    if server_id not in MCP_SERVERS:
        raise HTTPException(status_code=404, detail=f"MCP server '{server_id}' nebyl nalezen")
    
    # Pokud již máme spojení s tímto serverem, vrátíme info
    if server_id in server_tools:
        return {
            "message": f"Již jsme připojeni k serveru '{server_id}'",
            "server_id": server_id,
            "tools_count": len(server_tools[server_id])
        }
    
    # Podle režimu buď simulujeme nebo vytvoříme reálné spojení
    if not USE_REAL_CONNECTION:
        # SIMULOVANÝ REŽIM
        try:
            logger.info(f"Vytvářím simulované spojení s MCP serverem '{server_id}'")
            server_config = MCP_SERVERS[server_id]
            
            # Vytvoříme simulované nástroje
            simulated_tools = []
            for tool_name in server_config["tools"]:
                simulated_tools.append(type('Tool', (), {
                    'name': tool_name,
                    'description': f"Simulovaný nástroj {tool_name}",
                    'parameters': {"search_query": "string"}
                }))
            
            server_tools[server_id] = simulated_tools
            logger.info(f"Simulované spojení s MCP serverem '{server_id}' vytvořeno")
            
            return {
                "message": f"Úspěšně připojeno k serveru '{server_id}' (simulovaný režim)",
                "server_id": server_id,
                "tools_count": len(simulated_tools)
            }
        except Exception as e:
            logger.error(f"Chyba při simulovaném připojování k serveru '{server_id}': {e}")
            raise HTTPException(
                status_code=500, 
                detail=f"Nepodařilo se připojit k MCP serveru: {str(e)}"
            )
    else:
        # REÁLNÝ REŽIM
        try:
            # Vytvoříme reálné spojení s MCP serverem pomocí SessionManager
            logger.info(f"Vytvářím reálné spojení s MCP serverem '{server_id}'")
            
            # Získáme nebo vytvoříme session
            session = await session_manager.get_or_create_session(server_id)
            
            # Získáme seznam nástrojů
            tools = await session.list_tools()
            
            # Uložíme nástroje pro tento server
            server_tools[server_id] = tools.tools  # tools je ListToolsResult, potřebujeme .tools atribut
            
            logger.info(f"Spojení s MCP serverem '{server_id}' vytvořeno, nalezeno {len(tools.tools)} nástrojů")
            
            return {
                "message": f"Úspěšně připojeno k serveru '{server_id}'",
                "server_id": server_id,
                "tools_count": len(tools.tools)
            }
        except Exception as e:
            logger.error(f"Chyba při vytváření spojení s MCP serverem '{server_id}': {e}")
            raise HTTPException(
                status_code=500, 
                detail=f"Nepodařilo se připojit k MCP serveru: {str(e)}"
            )

@app.post("/query")
async def query(request: QueryRequest):
    """Provede dotaz na aktivní MCP server."""
    if request.server_id not in server_tools:
        raise HTTPException(
            status_code=404, 
            detail=f"Server '{request.server_id}' není připojen. Použijte /connect/{request.server_id} pro připojení."
        )
    
    try:
        if not USE_REAL_CONNECTION:
            # SIMULOVANÝ REŽIM - vracíme simulované odpovědi
            if request.tool_name:
                # Kontrola, zda nástroj existuje
                tool_exists = False
                for tool in server_tools[request.server_id]:
                    if tool.name == request.tool_name:
                        tool_exists = True
                        break
                
                if not tool_exists:
                    raise HTTPException(
                        status_code=404, 
                        detail=f"Nástroj '{request.tool_name}' nebyl nalezen na serveru '{request.server_id}'"
                    )
                
                return {
                    "result": f"Simulovaná odpověď na dotaz: {request.text} (s nástrojem {request.tool_name})",
                    "tool_used": request.tool_name,
                    "server": request.server_id
                }
            else:
                # Obecný dotaz - použijeme první dostupný nástroj
                tools = server_tools[request.server_id]
                if not tools:
                    raise HTTPException(status_code=500, detail="Server nemá žádné dostupné nástroje")
                
                default_tool = tools[0].name
                return {
                    "result": f"Simulovaná odpověď na dotaz: {request.text} (s výchozím nástrojem {default_tool})",
                    "tool_used": default_tool,
                    "server": request.server_id
                }
        else:
            # REÁLNÝ REŽIM - voláme skutečný nástroj
            # Získáme session z SessionManager
            try:
                session = await session_manager.get_or_create_session(request.server_id)
            except Exception as e:
                logger.error(f"Chyba při získávání session pro server '{request.server_id}': {e}")
                raise HTTPException(
                    status_code=500, 
                    detail=f"Nepodařilo se získat session pro server: {str(e)}"
                )
            
            if session is None:
                raise HTTPException(status_code=500, detail="Není vytvořena žádná aktivní session")
            
            if request.tool_name:
                # Volání konkrétního nástroje s parametry
                tool_params = request.tool_params or {"search_query": request.text}
                logger.info(f"Volám nástroj '{request.tool_name}' s parametry: {tool_params}")
                
                try:
                    result = await session.call_tool(request.tool_name, tool_params)
                    return {
                        "result": result.content[0].text if result.content else None,
                        "tool_used": request.tool_name,
                        "server": request.server_id
                    }
                except Exception as e:
                    logger.error(f"Chyba při volání nástroje '{request.tool_name}': {e}")
                    raise HTTPException(
                        status_code=500, 
                        detail=f"Chyba při volání nástroje: {str(e)}"
                    )
            else:
                # Obecný dotaz - použijeme první dostupný nástroj
                tools = server_tools[request.server_id]
                if not tools:
                    raise HTTPException(status_code=500, detail="Server nemá žádné dostupné nástroje")
                
                default_tool = tools[0].name
                logger.info(f"Volám výchozí nástroj '{default_tool}' s dotazem: {request.text}")
                
                try:
                    result = await session.call_tool(default_tool, {"search_query": request.text})
                    return {
                        "result": result.content[0].text if result.content else None,
                        "tool_used": default_tool,
                        "server": request.server_id
                    }
                except Exception as e:
                    logger.error(f"Chyba při volání výchozího nástroje '{default_tool}': {e}")
                    raise HTTPException(
                        status_code=500, 
                        detail=f"Chyba při volání výchozího nástroje: {str(e)}"
                    )
    
    except HTTPException:
        raise
    
    except Exception as e:
        logger.error(f"Chyba při dotazu na MCP server: {e}")
        raise HTTPException(status_code=500, detail=f"Chyba při dotazu na MCP server: {str(e)}")

@app.get("/tools/{server_id}")
async def list_tools(server_id: str):
    """Získá seznam nástrojů pro konkrétní MCP server."""
    if server_id not in MCP_SERVERS:
        raise HTTPException(status_code=404, detail=f"MCP server '{server_id}' nebyl nalezen")
    
    if server_id not in server_tools:
        raise HTTPException(
            status_code=404, 
            detail=f"Server '{server_id}' není připojen. Použijte /connect/{server_id} pro připojení."
        )
    
    tools_list = []
    for tool in server_tools[server_id]:
        tools_list.append({
            "name": tool.name,
            "description": tool.description,
            "inputSchema": tool.inputSchema
        })
    
    return {
        "server_id": server_id,
        "tools": tools_list
    }

# Spuštění serveru
if __name__ == "__main__":
    uvicorn.run("gateway:app", host="0.0.0.0", port=8089, reload=False)
