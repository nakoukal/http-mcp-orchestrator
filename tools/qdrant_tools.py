# tools/dwh_tool.py

import logging
import json
from pydantic import Field
from pydantic_ai import RunContext
# Importujeme agenta, Deps a debug_mode z qdrant_server.py
from servers.qdrant_server import server, Deps, debug_mode 

logger = logging.getLogger(__name__)

async def _perform_qdrant_search(
    deps: Deps,
    search_query: str,
    collection_name: str,
    top_k: int
) -> str:
    """Implementace vyhledávání v Qdrantu, nyní přímo v souboru nástroje."""
    if not deps.qdrant_client:
        logger.error(f"Qdrant klient není inicializován v závislostech. Nemohu vyhledávat v kolekci '{collection_name}'.")
        return f"Chyba: Qdrant klient není k dispozici. Prosím, zkontrolujte konfiguraci."

    logger.debug(f"Vyhledávání v kolekci '{collection_name}' s dotazem: '{search_query}', top_k: {top_k}")

    try:
        collections_info = await deps.qdrant_client.get_collections()
        existing_collections = [c.name for c in collections_info.collections]
        if collection_name not in existing_collections:
            logger.warning(f"Kolekce '{collection_name}' neexistuje v Qdrantu. Existující: {existing_collections}")
            return f"Nenalezena žádná relevantní dokumentace v kolekci '{collection_name}'. Kolekce neexistuje."
    except Exception as e:
        logger.error(f"Chyba při validaci kolekce {collection_name}: {e}", exc_info=True)
        return "Chyba při komunikaci s Qdrantem při validaci kolekce."

    try:
        embedding_response = await deps.openai.embeddings.create(
            input=search_query,
            model=deps.embedding_model_name,
        )
    except Exception as e:
        logger.error(f"Chyba při generování embeddingu pro '{search_query}': {e}", exc_info=True)
        return "Nepodařilo se vygenerovat embedding pro dotaz."

    assert len(embedding_response.data) == 1, (
        f'Očekával se 1 embedding, obdrženo {len(embedding_response.data)}, dotaz: {search_query!r}'
    )
    embedding = embedding_response.data[0].embedding

    try:
        response = await deps.qdrant_client.query_points(
            collection_name=collection_name,
            query=embedding,
            limit=top_k,
            with_payload=True,
        )
        search_results_list = response.points
    except Exception as e:
        logger.error(f"Chyba při vyhledávání v Qdrant pro kolekci {collection_name}: {e}", exc_info=True)
        return "Nepodařilo se získat dokumentaci z Qdrant."

    if not search_results_list:
        return "Nenalezena relevantní dokumentace."

    logger.info(f"Nalezeno {len(search_results_list)} bodů pro dotaz: {search_query} v kolekci {collection_name}")

    formatted_results_for_llm = []
    for hit in search_results_list:
        payload = hit.payload
        if debug_mode:
            logger.debug(f"Payload bodu z Qdrantu: {json.dumps(payload, indent=2, ensure_ascii=False)}")

        source_type = payload.get('type', 'Neznámé')
        file_name = payload.get('file_name', 'Neznámý dokument')
        page = str(payload.get('section_index', 'Není k dispozici'))
        text_content = payload.get('text', '')
        links = payload.get('links', [])
        image_links = payload.get('image_links', [])

        formatted_links = [
            f"[{link.get('text', 'Odkaz na zdroj')}]({link['url']})"
            for link in links
            if isinstance(link, dict) and link.get('url')
        ]
        links_section = "\n### Odkazy:\n" + ("\n".join(formatted_links) if formatted_links else "Žádné odkazy nejsou k dispozici.")

        formatted_images = [
            f"![{img.get('alt_text', 'Obrázek')}]({img['url']})"
            for img in image_links
            if isinstance(img, dict) and img.get('url')
        ]
        images_section = "\n### Obrázky:\n" + ("\n".join(formatted_images) if formatted_images else "Žádné obrázky nejsou k dispozici.")

        source_info_lines = [
            "--- Source Document ---",
            f"Source Type: {source_type}",
            f"PDF Name: {file_name}",
            f"Page: {page}",
            "--- Content ---",
            text_content,
            links_section,
            images_section,
            "---"
        ]
        if debug_mode:
            logger.debug(f"Formátovaný výstup pro LLM: {source_info_lines}")
        
        formatted_results_for_llm.append("\n".join(source_info_lines))

    return '\n\n'.join(formatted_results_for_llm)


@server.tool()
async def search_qdrant_collection(
    search_query: str = Field(..., description="Dotaz k vyhledání v kolekci."),
    collection_name: str = Field("dwh", description="Název kolekce, ve které se má vyhledávat (např. 'dwh', 'imt', 'docs')."),
    top_k: int = Field(4, description="Počet nejpodobnějších dokumentů k vyhledání.")
) -> str:
    """
    Vyhledá relevantní dokumenty v zadané Qdrant kolekci. Použijte tento nástroj pro dotazy týkající se uložených dokumentů.
    Příklad: 'Jaké jsou definice pro prodeje?', 'Kde najdu report o zákaznících?', 'Jak se počítá churn rate?'
    """
    # Získáme kontext pomocí server.get_context()
    context = server.get_context()
    deps = context.request_context.lifespan_context
    
    return await _perform_qdrant_search(deps, search_query, collection_name, top_k)