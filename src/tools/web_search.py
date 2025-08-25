import json
import time
import uuid
from typing import Optional
from datetime import datetime
from pydantic import BaseModel, Field
from langchain_core.tools import tool
from tavily import TavilyClient
from src.config.config import TAVILY_API_KEY, LOGS_DIR
from src.utils.logging_utils import log_jsonl

# Log específico para búsquedas web
WEB_SEARCH_LOG = LOGS_DIR / "tool_calls_web_search.jsonl"

class WebSearchInput(BaseModel):
    query: str = Field(..., description="Consulta de búsqueda para obtener información de Internet")
    location: Optional[str] = Field(default=None, description="Ubicación específica para la búsqueda (opcional)")
    search_type: Optional[str] = Field(default="general", description="Tipo de búsqueda: 'general', 'tourism', 'restaurants', 'hotels'")

@tool("search_web_info", args_schema=WebSearchInput)
def search_web_info(query: str, location: Optional[str] = None, search_type: Optional[str] = "general") -> str:
    """
    Busca información actualizada en Internet usando Tavily para lugares y recomendaciones fuera de Tenerife.
    :param query: Consulta de búsqueda.
    :param location: Ubicación específica (opcional).
    :param search_type: Tipo de búsqueda para mejorar resultados.
    :return: Cadena JSON con información encontrada.
    """
    started = time.time()
    call_id = str(uuid.uuid4())
    record = {
        "ts": datetime.utcnow().isoformat(),
        "tool": "search_web_info",
        "call_id": call_id,
        "input": {"query": query, "location": location, "search_type": search_type}
    }

    try:
        if not TAVILY_API_KEY:
            raise ValueError("API key de Tavily no configurada")

        tavily_client = TavilyClient(TAVILY_API_KEY)

        # Construir consulta optimizada
        search_query = build_search_query(query, location, search_type)

        # Realizar búsqueda con Tavily
        response = tavily_client.search(
            query=search_query,
            search_depth="advanced",
            max_results=8,
            include_domains=get_relevant_domains(search_type),
            include_answer=True
        )

        # Procesar resultados
        processed_info = process_search_results(response, search_type)

        out = {
            "ok": True,
            "data": processed_info,
            "search_query": search_query,
            "results_count": len(response.get("results", []))
        }

        record["ok"] = True
        record["duration_s"] = round(time.time() - started, 3)
        log_jsonl(WEB_SEARCH_LOG, {**record, "output": out})

        return json.dumps(out, ensure_ascii=False)

    except Exception as e:
        out = {"ok": False, "error": str(e)}
        record["ok"] = False
        record["duration_s"] = round(time.time() - started, 3)
        log_jsonl(WEB_SEARCH_LOG, {**record, "output": out})
        return json.dumps(out, ensure_ascii=False)


def build_search_query(query: str, location: Optional[str], search_type: str) -> str:
    """
    Construye una consulta de búsqueda optimizada.
    :param query: Consulta original.
    :param location: Ubicación específica.
    :param search_type: Tipo de búsqueda.
    :return: Consulta optimizada.
    """
    base_query = query

    if location:
        base_query = f"{query} {location}"

    # Añadir términos específicos según el tipo de búsqueda
    if search_type == "tourism":
        base_query += " turismo attractions que ver lugares visitar"
    elif search_type == "restaurants":
        base_query += " restaurantes donde comer mejores lugares food"
    elif search_type == "hotels":
        base_query += " hoteles alojamiento donde dormir accommodation"

    return base_query


def get_relevant_domains(search_type: str) -> list:
    """
    Obtiene dominios relevantes según el tipo de búsqueda.
    :param search_type: Tipo de búsqueda.
    :return: Lista de dominios relevantes.
    """
    base_domains = ["wikipedia.org", "tripadvisor.com", "booking.com"]

    if search_type == "tourism":
        return base_domains + ["lonelyplanet.com", "timeout.com", "viator.com", "getyourguide.com"]
    elif search_type == "restaurants":
        return base_domains + ["yelp.com", "zomato.com", "opentable.com", "foursquare.com"]
    elif search_type == "hotels":
        return base_domains + ["expedia.com", "hotels.com", "agoda.com", "airbnb.com"]
    else:
        return base_domains + ["lonelyplanet.com", "timeout.com"]


def process_search_results(response: dict, search_type: str) -> dict:
    """
    Procesa los resultados de Tavily para extraer información relevante.
    :param response: Respuesta de Tavily.
    :param search_type: Tipo de búsqueda.
    :return: Información procesada.
    """
    results = response.get("results", [])
    answer = response.get("answer", "")

    processed = {
        "summary": answer,
        "recommendations": [],
        "sources": []
    }

    for result in results[:6]:  # Limitar a 6 resultados principales
        title = result.get("title", "")
        content = result.get("content", "")
        url = result.get("url", "")

        # Extraer información específica según el tipo
        recommendation = extract_recommendation(title, content, search_type)

        if recommendation:
            processed["recommendations"].append(recommendation)

        processed["sources"].append({
            "title": title,
            "url": url,
            "snippet": content[:200] + "..." if len(content) > 200 else content
        })

    return processed


def extract_recommendation(title: str, content: str, search_type: str) -> Optional[dict]:
    """
    Extrae recomendaciones específicas del contenido.
    :param title: Título del resultado.
    :param content: Contenido del resultado.
    :param search_type: Tipo de búsqueda.
    :return: Diccionario con recomendación o None.
    """
    import re

    recommendation = {
        "name": title,
        "description": content[:300] + "..." if len(content) > 300 else content,
        "type": search_type
    }

    # Extraer información específica según el tipo
    if search_type == "restaurants":
        # Buscar información de precios, ratings, etc.
        rating_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:stars?|/5|rating)', content.lower())
        if rating_match:
            recommendation["rating"] = rating_match.group(1)

    elif search_type == "hotels":
        # Buscar precios de hoteles
        price_match = re.search(r'[\$€](\d+)', content)
        if price_match:
            recommendation["price_from"] = price_match.group(1)

    elif search_type == "tourism":
        # Buscar horarios, precios de entrada
        hours_match = re.search(r'(\d{1,2}:\d{2}\s*(?:am|pm)?.*\d{1,2}:\d{2}\s*(?:am|pm)?)', content.lower())
        if hours_match:
            recommendation["hours"] = hours_match.group(1)

    return recommendation


# Exportar la herramienta
TOOLS = [search_web_info]