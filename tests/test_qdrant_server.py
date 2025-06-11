"""
Testy pro MCP servery.
"""
import os
import sys
import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from typing import Dict, List, Any

# Přidáme kořenovou složku do PYTHONPATH, abychom mohli importovat moduly projektu
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from servers.qdrant_server import Deps, run_agent_with_tools, server

# --- UNIT TESTY ---

@pytest.fixture
def mock_deps():
    """Fixture, která vytvoří mockované závislosti."""
    deps = MagicMock(spec=Deps)
    deps.openai = AsyncMock()
    deps.qdrant_client = AsyncMock()
    deps.embedding_model_name = "test-embeddings"
    
    # Nastavíme chování metod Qdrant klienta
    deps.qdrant_client.search.return_value = [
        MagicMock(
            id="doc1",
            score=0.95,
            payload={
                "text": "Testovací dokument 1",
                "metadata": {
                    "source_type": "pdf",
                    "file_name": "test.pdf",
                    "page": 1,
                    "links": [{"text": "Test Link", "url": "https://example.com"}],
                    "image_links": [{"url": "https://example.com/image.jpg", "alt_text": "Test Image"}]
                }
            }
        )
    ]
    
    return deps

@pytest.fixture
def mock_get_rag_deps(mock_deps):
    """Fixture, která zamockuje funkci get_rag_deps."""
    with patch("servers.qdrant_server.get_rag_deps") as mock:
        # Nastavíme async funkci, která vrací mock_deps
        async def mock_get_deps():
            return mock_deps
        mock.side_effect = mock_get_deps
        yield

@pytest.fixture
def mock_server_agent():
    """Fixture, která zamockuje server_agent."""
    with patch("servers.qdrant_server.server_agent") as mock_agent:
        # Použijeme AsyncMock pro run metodu, protože bude použita s 'await'
        mock_agent.run = AsyncMock(return_value=MagicMock(
            output="Mockovaná odpověď od LLM.",
            usage=MagicMock(
                tool_calls=[
                    MagicMock(
                        tool_name="search_qdrant_collection",
                        args={"collection_name": "dwh", "search_query": "test"},
                        result="Výsledek vyhledávání"
                    )
                ]
            )
        ))
        yield mock_agent

# --- TESTY FUNKCIONALITY ---

@pytest.mark.asyncio
async def test_run_agent_with_tools(mock_get_rag_deps, mock_server_agent, mock_deps):
    """Test, že run_agent_with_tools funguje správně."""
    result = await run_agent_with_tools("Testovací dotaz")
    
    # Ověříme, že agent byl spuštěn
    mock_server_agent.run.assert_called_once()
    
    # Ověříme strukturu výsledku
    assert "output" in result
    assert "sources" in result
    assert isinstance(result["sources"], list)
    assert len(result["sources"]) > 0
    
    # Ověříme, že Qdrant klient byl uzavřen
    mock_deps.qdrant_client.close.assert_called_once()

# --- TESTY NÁSTROJŮ ---

@pytest.mark.asyncio
async def test_search_qdrant_collection():
    """Test, že nástroj search_qdrant_collection je správně zaregistrován."""
    # Získáme seznam nástrojů ze serveru
    tools = server._tool_manager.list_tools()
    
    # Ověříme, že nástroj existuje
    tool_names = [tool.name for tool in tools]
    assert "search_qdrant_collection" in tool_names
    
    # Najdeme nástroj search_qdrant_collection
    search_tool = next((tool for tool in tools if tool.name == "search_qdrant_collection"), None)
    assert search_tool is not None
    
    # Ověříme, že nástroj má správné parametry
    parameters = search_tool.parameters["properties"]
    assert "search_query" in parameters
    assert "collection_name" in parameters
    assert "top_k" in parameters
    
    # Ověříme výchozí hodnoty
    assert parameters["collection_name"]["default"] == "dwh"
    assert parameters["top_k"]["default"] == 4

if __name__ == "__main__":
    pytest.main(["-xvs", __file__])
