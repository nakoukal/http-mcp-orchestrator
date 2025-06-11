"""
Testy pro MCP Gateway API.
"""
import os
import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi.testclient import TestClient
import sys
from typing import Dict, List, Any

# Přidáme kořenovou složku do PYTHONPATH, abychom mohli importovat moduly projektu
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from gateway import app, MCP_SERVERS, ClientSession, get_or_create_session

# Testovací klient pro FastAPI
client = TestClient(app)

# --- JEDNOTKOVÉ TESTY ---

def test_root_endpoint():
    """Test, že základní endpoint vrátí očekávanou odpověď."""
    response = client.get("/")
    assert response.status_code == 200
    assert "version" in response.json()

@pytest.mark.parametrize("server_id", list(MCP_SERVERS.keys()))
def test_server_configuration(server_id):
    """Test, že konfigurace serveru obsahuje všechny potřebné klíče."""
    server_config = MCP_SERVERS[server_id]
    assert "name" in server_config
    assert "command" in server_config
    assert "args" in server_config
    assert "env" in server_config
    assert "description" in server_config
    assert "tools" in server_config
    assert isinstance(server_config["tools"], list)

# --- INTEGRAČNÍ TESTY S MOCKY ---

@pytest.fixture
def mock_client_session():
    """Fixture, která vytvoří mock pro ClientSession."""
    with patch("gateway.ClientSession") as mock_session:
        # Vytvoříme asynchronní mock pro ClientSession
        mock_session_instance = AsyncMock()
        
        # Vytvoříme asynchronní kontextový manager
        async def mock_aenter(*args, **kwargs):
            return mock_session_instance
        
        async def mock_aexit(*args, **kwargs):
            pass
        
        # Nastavíme asynchronní context manager metody
        mock_session.return_value.__aenter__ = mock_aenter
        mock_session.return_value.__aexit__ = mock_aexit
        
        # Vytvoříme třídu pro simulaci nástroje s atributy
        class MockTool:
            def __init__(self, name, description, parameters):
                self.name = name
                self.description = description
                self.parameters = parameters
        
        # Nastavíme chování metod session instance
        async def mock_initialize(*args, **kwargs):
            return None
        
        async def mock_list_tools(*args, **kwargs):
            return [
                MockTool(
                    name="search_qdrant_collection",
                    description="Vyhledává v Qdrant kolekci",
                    parameters={"search_query": "string", "collection_name": "string", "top_k": "integer"}
                )
            ]
        
        class ContentItem:
            def __init__(self, text):
                self.text = text
        
        # Set up mock response
        mock_response = MagicMock()
        mock_response.content = [ContentItem("Mockovaná odpověď z nástroje")]
        
        # Create proper AsyncMock for call_tool method with predefined return value
        mock_call_tool = AsyncMock(return_value=mock_response)
        
        mock_session_instance.initialize = mock_initialize
        mock_session_instance.list_tools = mock_list_tools
        mock_session_instance.call_tool = mock_call_tool
        
        yield mock_session_instance

@pytest.fixture
def mock_stdio_client():
    """Fixture, která vytvoří mock pro stdio_client."""
    with patch("gateway.stdio_client") as mock_stdio:
        # Vytvoříme asynchronní mock, který vrací konkrétní hodnoty
        read_stream = AsyncMock()
        write_stream = AsyncMock()
        
        # Vytvoříme asynchronní implementaci, která vrátí tuple (read_stream, write_stream)
        async def mock_stdio_impl(*args, **kwargs):
            return (read_stream, write_stream)
        
        # Použijeme side_effect místo return_value pro asynchronní funkci
        mock_stdio.side_effect = mock_stdio_impl
        yield mock_stdio

@pytest.mark.asyncio
async def test_get_or_create_session_creates_new_session(mock_stdio_client, mock_client_session):
    """Test, že get_or_create_session vytvoří novou relaci, pokud neexistuje."""
    # Resetujeme globální stav active_sessions
    import gateway
    gateway.active_sessions = {}
    
    with patch("gateway.ClientSession", return_value=MagicMock(__aenter__=AsyncMock(return_value=mock_client_session))):
        server_id = list(MCP_SERVERS.keys())[0]
        session_info = await get_or_create_session(server_id)
        
        assert session_info["session"] == mock_client_session
        assert "read" in session_info
        assert "write" in session_info
        assert "tools" in session_info
        assert len(session_info["tools"]) > 0

@pytest.mark.asyncio
async def test_get_or_create_session_reuses_existing_session(mock_stdio_client, mock_client_session):
    """Test, že get_or_create_session znovu použije existující relaci."""
    # Nastavíme existující relaci
    import gateway
    server_id = list(MCP_SERVERS.keys())[0]
    gateway.active_sessions = {
        server_id: {
            "session": mock_client_session,
            "read": AsyncMock(),
            "write": AsyncMock(),
            "tools": [MagicMock()]
        }
    }
    
    with patch("gateway.ClientSession", return_value=MagicMock(__aenter__=AsyncMock(return_value=mock_client_session))):
        session_info = await get_or_create_session(server_id)
        
        # Ověříme, že se použila existující relace a nevytvořila se nová
        assert session_info["session"] == mock_client_session
        mock_stdio_client.assert_not_called()

# --- API TESTY ---

@pytest.mark.asyncio
async def test_list_servers_endpoint(mock_stdio_client, mock_client_session):
    """Test, že endpoint /servers vrátí seznam serverů."""
    # Resetujeme globální stav active_sessions
    import gateway
    gateway.active_sessions = {}
    
    with patch("gateway.get_or_create_session", new_callable=AsyncMock) as mock_get_session:
        # Use the mock_client_session's list_tools result directly
        mock_get_session.return_value = {
            "session": mock_client_session,
            "tools": await mock_client_session.list_tools()
        }
        
        response = client.get("/servers")
        
        assert response.status_code == 200
        servers = response.json()
        assert isinstance(servers, list)
        assert len(servers) == len(MCP_SERVERS)
        
        for server in servers:
            assert "id" in server
            assert "name" in server
            assert "description" in server
            assert "tools" in server
            assert "status" in server

@pytest.mark.asyncio
async def test_tools_endpoint(mock_stdio_client, mock_client_session):
    """Test, že endpoint /tools/{server_id} vrátí nástroje pro daný server."""
    # Resetujeme globální stav active_sessions
    import gateway
    gateway.active_sessions = {}
    
    # Use the mock_client_session's list_tools result directly
    with patch("gateway.get_or_create_session", new_callable=AsyncMock) as mock_get_session:
        mock_get_session.return_value = {
            "session": mock_client_session,
            "tools": await mock_client_session.list_tools()
        }
        
        server_id = list(MCP_SERVERS.keys())[0]
        response = client.get(f"/tools/{server_id}")
        
        assert response.status_code == 200
        tools_response = response.json()
        assert "server_id" in tools_response
        assert tools_response["server_id"] == server_id
        assert "tools" in tools_response
        assert isinstance(tools_response["tools"], list)
        assert len(tools_response["tools"]) > 0
        
        for tool in tools_response["tools"]:
            assert "name" in tool
            assert "description" in tool
            assert "parameters" in tool

@pytest.mark.asyncio
async def test_query_endpoint_with_tool_name(mock_stdio_client, mock_client_session):
    """Test, že endpoint /query s parametrem tool_name zavolá konkrétní nástroj."""
    # Resetujeme globální stav active_sessions
    import gateway
    gateway.active_sessions = {}
    
    with patch("gateway.get_or_create_session", new_callable=AsyncMock) as mock_get_session:
        mock_get_session.return_value = {
            "session": mock_client_session,
            "tools": await mock_client_session.list_tools()
        }
        
        server_id = list(MCP_SERVERS.keys())[0]
        tool_name = "search_qdrant_collection"
        query_text = "Testovací dotaz"
        
        response = client.post("/query", json={
            "text": query_text,
            "server_id": server_id,
            "tool_name": tool_name,
            "tool_params": {"collection_name": "test", "top_k": 3}
        })
        
        assert response.status_code == 200
        result = response.json()
        assert "result" in result
        assert "tool_used" in result
        assert result["tool_used"] == tool_name
        assert "server" in result
        assert result["server"] == server_id
        
        # Ověříme, že byl volán správný nástroj se správnými parametry
        mock_client_session.call_tool.assert_called_once()
        args, kwargs = mock_client_session.call_tool.call_args
        assert args[0] == tool_name
        assert "collection_name" in args[1]
        assert args[1]["collection_name"] == "test"

@pytest.mark.asyncio
async def test_query_endpoint_without_tool_name(mock_stdio_client, mock_client_session):
    """Test, že endpoint /query bez parametru tool_name použije výchozí nástroj."""
    # Resetujeme globální stav active_sessions
    import gateway
    gateway.active_sessions = {}
    
    with patch("gateway.get_or_create_session", new_callable=AsyncMock) as mock_get_session:
        mock_get_session.return_value = {
            "session": mock_client_session,
            "tools": await mock_client_session.list_tools()
        }
        
        server_id = list(MCP_SERVERS.keys())[0]
        query_text = "Testovací dotaz"
        
        response = client.post("/query", json={
            "text": query_text,
            "server_id": server_id
        })
        
        assert response.status_code == 200
        result = response.json()
        assert "result" in result
        assert "tool_used" in result
        assert "server" in result
        assert result["server"] == server_id
        
        # Ověříme, že byl volán výchozí nástroj se správnými parametry
        mock_client_session.call_tool.assert_called_once()
        args, kwargs = mock_client_session.call_tool.call_args
        assert "search_query" in args[1]
        assert args[1]["search_query"] == query_text

# --- TESTY CHYBOVÝCH STAVŮ ---

@pytest.mark.asyncio
async def test_query_endpoint_with_invalid_server_id():
    """Test, že endpoint /query s neplatným server_id vrátí chybu 404."""
    response = client.post("/query", json={
        "text": "Testovací dotaz",
        "server_id": "neexistujici_server"
    })
    
    assert response.status_code == 404
    assert "detail" in response.json()

@pytest.mark.asyncio
async def test_tools_endpoint_with_invalid_server_id():
    """Test, že endpoint /tools s neplatným server_id vrátí chybu 404."""
    response = client.get("/tools/neexistujici_server")
    
    assert response.status_code == 404
    assert "detail" in response.json()

# --- TESTY S CHYBAMI PŘI PŘIPOJENÍ ---

@pytest.mark.asyncio
async def test_get_or_create_session_handles_connection_error():
    """Test, že get_or_create_session zpracuje chybu při připojení k serveru."""
    # Resetujeme globální stav active_sessions
    import gateway
    gateway.active_sessions = {}
    
    with patch("gateway.stdio_client", side_effect=Exception("Simulovaná chyba připojení")):
        server_id = list(MCP_SERVERS.keys())[0]
        
        with pytest.raises(Exception) as excinfo:
            await get_or_create_session(server_id)
        
        assert "Nepodařilo se připojit k MCP serveru" in str(excinfo.value)

if __name__ == "__main__":
    pytest.main(["-xvs", __file__])
