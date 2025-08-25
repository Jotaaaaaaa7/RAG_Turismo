import json
import time
import uuid
import random
import requests
from typing import Optional, Dict, Any
from datetime import datetime, date
from pydantic import BaseModel, Field, ValidationError
from langchain_core.tools import tool
from tavily import TavilyClient
from src.config.config import WEATHER_LOG, TAVILY_API_KEY
from src.utils.logging_utils import log_jsonl


class WeatherInput(BaseModel):
    fecha: str = Field(..., description="Fecha en formato ISO YYYY-MM-DD")
    ubicacion: Optional[str] = Field(default=None, description="Ciudad o 'lat,lon'")


def iso_date_or_error(s: str) -> date:
    """
    Convierte una cadena en formato ISO (YYYY-MM-DD) a un objeto date.
    :param s: Cadena de fecha en formato ISO.
    :return: Objeto date correspondiente.
    """
    try:
        return datetime.fromisoformat(s).date()
    except Exception as e:
        raise ValueError(f"Fecha inválida. Usa YYYY-MM-DD. Error: {e}")


def simulate_weather(d: date) -> Dict[str, Any]:
    """
    Simula datos meteorológicos para una fecha dada usando un generador de números aleatorios determinista basado en la fecha.
    :param d: Fecha para la cual simular el clima.
    :return: Diccionario con datos meteorológicos simulados.
    """
    rnd = random.Random(int(d.strftime("%Y%m%d")))
    conds = ["despejado", "parcialmente nublado", "nublado", "lluvia ligera", "tormenta", "chubascos"]
    return {
        "provider": "simulado",
        "date": d.isoformat(),
        "temp_c": round(rnd.uniform(8, 35), 1),
        "condition": rnd.choice(conds),
        "precip_mm": round(max(0.0, rnd.gauss(2.0, 3.0)), 1),
        "wind_kmh": round(max(0.0, rnd.gauss(15.0, 7.0)), 1),
    }


def fetch_tavily_weather(ubicacion: str, fecha: str) -> Optional[Dict[str, Any]]:
    """
    Obtiene datos meteorológicos usando Tavily Search API.
    :param ubicacion: Ubicación para consultar el clima.
    :param fecha: Fecha en formato ISO.
    :return: Diccionario con datos meteorológicos o None si falla.
    """
    try:
        # Necesitarás configurar tu API key de Tavily
        # Puedes obtenerla desde: https://tavily.com/
        tavily_client = TavilyClient(TAVILY_API_KEY)

        # Construir query de búsqueda
        query = f"weather forecast {ubicacion} {fecha} temperature precipitation wind"

        # Realizar búsqueda con Tavily
        response = tavily_client.search(
            query=query,
            search_depth="advanced",
            max_results=5,
            include_domains=["weather.com", "accuweather.com", "weatherapi.com", "openweathermap.org"]
        )

        # Extraer información relevante de los resultados
        weather_data = extract_weather_from_results(response.get("results", []), fecha)

        if weather_data:
            return {
                "provider": "tavily",
                "date": fecha,
                **weather_data
            }

        return None

    except Exception as e:
        print(f"Error fetching weather from Tavily: {e}")
        return None


def extract_weather_from_results(results: list, fecha: str) -> Optional[Dict[str, Any]]:
    """
    Extrae información meteorológica de los resultados de Tavily.
    :param results: Lista de resultados de Tavily.
    :param fecha: Fecha objetivo.
    :return: Diccionario con datos meteorológicos extraídos.
    """
    try:
        weather_info = {}

        for result in results:
            content = result.get("content", "").lower()
            title = result.get("title", "").lower()

            # Buscar temperatura
            import re
            temp_patterns = [
                r'(\d+)°?[cf]',
                r'temperature[:\s]+(\d+)',
                r'high[:\s]+(\d+)',
                r'low[:\s]+(\d+)'
            ]

            for pattern in temp_patterns:
                matches = re.findall(pattern, content)
                if matches and "temp_c" not in weather_info:
                    weather_info["temp_c"] = int(matches[0])
                    break

            # Buscar condiciones del tiempo
            conditions = ["sunny", "cloudy", "rainy", "stormy", "clear", "overcast", "partly cloudy"]
            for condition in conditions:
                if condition in content:
                    weather_info["condition"] = condition
                    break

            # Buscar precipitación
            precip_patterns = [
                r'precipitation[:\s]+(\d+(?:\.\d+)?)',
                r'rain[:\s]+(\d+(?:\.\d+)?)',
                r'(\d+(?:\.\d+)?)mm'
            ]

            for pattern in precip_patterns:
                matches = re.findall(pattern, content)
                if matches and "precip_mm" not in weather_info:
                    weather_info["precip_mm"] = float(matches[0])
                    break

            # Buscar viento
            wind_patterns = [
                r'wind[:\s]+(\d+(?:\.\d+)?)',
                r'(\d+(?:\.\d+)?)\s*km/?h'
            ]

            for pattern in wind_patterns:
                matches = re.findall(pattern, content)
                if matches and "wind_kmh" not in weather_info:
                    weather_info["wind_kmh"] = float(matches[0])
                    break

        return weather_info if weather_info else None

    except Exception as e:
        print(f"Error extracting weather data: {e}")
        return None


def fetch_open_meteo(lat: float, lon: float, d: date) -> Optional[Dict[str, Any]]:
    """
    Obtiene datos meteorológicos reales de Open-Meteo para una ubicación y fecha dadas.
    :param lat: Latitud de la ubicación.
    :param lon: Longitud de la ubicación.
    :param d: Fecha para la cual obtener el clima.
    :return: Diccionario con datos meteorológicos o None si no están disponibles.
    """
    try:
        url = (
            "https://api.open-meteo.com/v1/forecast?"
            f"latitude={lat}&longitude={lon}&daily=temperature_2m_max,temperature_2m_min,"
            "precipitation_sum,windspeed_10m_max,weathercode&timezone=auto"
        )

        r = requests.get(url, timeout=10)
        r.raise_for_status()
        data = r.json()
        days = data.get("daily", {})
        dates = days.get("time", [])

        if d.isoformat() not in dates:
            return None

        idx = dates.index(d.isoformat())

        def pick(key, default=None):
            arr = days.get(key, [])
            return arr[idx] if idx < len(arr) else default

        code = pick("weathercode", None)
        code_map = {
            0: "despejado",
            1: "principalmente despejado",
            2: "parcialmente nublado",
            3: "nublado",
            61: "lluvia ligera",
            63: "lluvia",
            65: "lluvia intensa",
            95: "tormenta",
        }

        return {
            "provider": "open-meteo",
            "date": d.isoformat(),
            "temp_c_min": pick("temperature_2m_min"),
            "temp_c_max": pick("temperature_2m_max"),
            "precip_mm": pick("precipitation_sum"),
            "wind_kmh_max": pick("windspeed_10m_max"),
            "condition": code_map.get(code, f"código {code}"),
        }
    except Exception:
        return None


def geocode_nominatim(query: str) -> Optional[Dict[str, float]]:
    """
    Geocodifica una ubicación usando el servicio Nominatim de OpenStreetMap.
    :param query: Cadena de ubicación.
    :return: Diccionario con 'lat' y 'lon' o None si no se encuentra.
    """
    try:
        url = "https://nominatim.openstreetmap.org/search"
        r = requests.get(url, params={"q": query, "format": "json", "limit": 1},
                        headers={"User-Agent": "llm-student"}, timeout=10)
        r.raise_for_status()
        arr = r.json()
        if not arr:
            return None
        return {"lat": float(arr[0]["lat"]), "lon": float(arr[0]["lon"])}
    except Exception:
        return None


def parse_loc(s: Optional[str]) -> Optional[Dict[str, float]]:
    """
    Parsea una ubicación que puede ser 'lat,lon' o un nombre de lugar.
    :param s: Cadena de ubicación o None.
    :return: Diccionario con 'lat' y 'lon' o None si no se puede determinar.
    """
    if not s:
        return None
    s = s.strip()
    if "," in s and all(p.replace(".", "", 1).replace("-", "", 1).isdigit() for p in s.split(",")):
        lat, lon = s.split(",")
        return {"lat": float(lat), "lon": float(lon)}
    return geocode_nominatim(s)


@tool("get_weather", args_schema=WeatherInput)
def get_weather(fecha: str, ubicacion: Optional[str] = None) -> str:
    """
    Obtiene datos meteorológicos usando Tavily como fuente principal, con fallback a Open-Meteo y simulación.
    :param fecha: Fecha en formato ISO (YYYY-MM-DD).
    :param ubicacion: Ubicación como ciudad o 'lat,lon' (opcional).
    :return: Cadena JSON con los datos meteorológicos o error.
    """
    started = time.time()
    call_id = str(uuid.uuid4())
    record = {"ts": datetime.utcnow().isoformat(), "tool": "get_weather",
              "call_id": call_id, "input": {"fecha": fecha, "ubicacion": ubicacion}}

    try:
        d = iso_date_or_error(fecha)
        ubicacion_final = ubicacion if ubicacion else "Madrid, España"

        # Intentar primero con Tavily
        weather_data = fetch_tavily_weather(ubicacion_final, fecha)

        # Si Tavily falla, usar Open-Meteo como fallback
        if weather_data is None:
            loc = parse_loc(ubicacion) if ubicacion else {"lat": 40.4168, "lon": -3.7038}  # Madrid por defecto
            if loc:
                weather_data = fetch_open_meteo(loc["lat"], loc["lon"], d)

        # Si ambos fallan, simular datos
        if weather_data is None:
            weather_data = simulate_weather(d)

        out = {"ok": True, "data": weather_data}
        record["ok"] = True
        record["duration_s"] = round(time.time() - started, 3)
        log_jsonl(WEATHER_LOG, {**record, "output": out})
        return json.dumps(out, ensure_ascii=False)

    except Exception as e:
        out = {"ok": False, "error": str(e)}
        record["ok"] = False
        record["duration_s"] = round(time.time() - started, 3)
        log_jsonl(WEATHER_LOG, {**record, "output": out})
        return json.dumps(out, ensure_ascii=False)


TOOLS = [get_weather]