import json
import time
import uuid
from datetime import datetime
from typing import Optional
from pathlib import Path
from pydantic import BaseModel, Field
from langchain_core.tools import tool
from src.config.config import DATE_LOG
from src.utils.logging_utils import log_jsonl


class DateInput(BaseModel):
    timezone: Optional[str] = Field(default=None, description="Zona horaria (ej: 'Europe/Madrid', 'UTC'). Si no se especifica, usa la hora local del sistema.")
    format_type: Optional[str] = Field(default="complete", description="Tipo de formato: 'complete' (completo), 'date_only' (solo fecha), 'time_only' (solo hora)")


def get_datetime_info(timezone: Optional[str] = None, format_type: str = "complete") -> dict:
    """
    Obtiene información completa de fecha y hora actual.
    :param timezone: Zona horaria opcional.
    :param format_type: Tipo de formato de salida.
    :return: Diccionario con información de fecha y hora.
    """
    try:
        # Obtener datetime actual
        if timezone:
            import pytz
            tz = pytz.timezone(timezone)
            now = datetime.now(tz)
        else:
            now = datetime.now()

        # Días de la semana en español
        dias_semana = [
            "Lunes", "Martes", "Miércoles", "Jueves",
            "Viernes", "Sábado", "Domingo"
        ]

        # Meses en español
        meses = [
            "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
            "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"
        ]

        # Información base
        info = {
            "timestamp_iso": now.isoformat(),
            "timestamp_unix": int(now.timestamp()),
            "dia_semana": dias_semana[now.weekday()],
            "dia": now.day,
            "mes": now.month,
            "mes_nombre": meses[now.month - 1],
            "año": now.year,
            "hora": now.hour,
            "minuto": now.minute,
            "segundo": now.second,
            "timezone": str(now.tzinfo) if now.tzinfo else "Local",
        }

        # Formatos adicionales
        info.update({
            "fecha_formatted": f"{info['dia_semana']}, {info['dia']} de {info['mes_nombre']} de {info['año']}",
            "hora_formatted": f"{info['hora']:02d}:{info['minuto']:02d}:{info['segundo']:02d}",
            "fecha_iso": now.strftime("%Y-%m-%d"),
            "hora_12h": now.strftime("%I:%M:%S %p"),
            "semana_del_año": now.isocalendar()[1],
            "dia_del_año": now.timetuple().tm_yday,
        })

        # Filtrar según el tipo de formato solicitado
        if format_type == "date_only":
            return {k: v for k, v in info.items() if 'hora' not in k.lower() or k in ['hora_formatted', 'hora_12h']}
        elif format_type == "time_only":
            return {k: v for k, v in info.items() if 'hora' in k.lower() or 'minuto' in k.lower() or 'segundo' in k.lower() or k in ['timestamp_iso', 'timestamp_unix', 'timezone']}
        else:  # complete
            return info

    except Exception as e:
        raise ValueError(f"Error al obtener fecha y hora: {e}")


@tool("get_current_date", args_schema=DateInput)
def get_current_date(timezone: Optional[str] = None, format_type: Optional[str] = "complete") -> str:
    """
    Obtiene la fecha y hora actual del sistema con información detallada.
    :param timezone: Zona horaria opcional (ej: 'Europe/Madrid', 'UTC', 'America/New_York').
    :param format_type: Tipo de formato - 'complete' (por defecto), 'date_only', 'time_only'.
    :return: Cadena JSON con información completa de fecha y hora.
    """
    started = time.time()
    call_id = str(uuid.uuid4())
    record = {
        "ts": datetime.utcnow().isoformat(),
        "tool": "get_current_date",
        "call_id": call_id,
        "input": {"timezone": timezone, "format_type": format_type}
    }

    try:
        # Validar format_type
        valid_formats = ["complete", "date_only", "time_only"]
        if format_type not in valid_formats:
            format_type = "complete"

        datetime_info = get_datetime_info(timezone, format_type)

        out = {
            "ok": True,
            "data": datetime_info,
            "description": f"Fecha y hora actual ({format_type})"
        }

        record["ok"] = True
        record["duration_s"] = round(time.time() - started, 3)
        log_jsonl(DATE_LOG, {**record, "output": out})

        return json.dumps(out, ensure_ascii=False)

    except Exception as e:
        out = {"ok": False, "error": str(e)}
        record["ok"] = False
        record["duration_s"] = round(time.time() - started, 3)
        log_jsonl(DATE_LOG, {**record, "output": out})
        return json.dumps(out, ensure_ascii=False)


@tool("get_simple_date")
def get_simple_date() -> str:
    """
    Obtiene la fecha actual en formato simple y legible.
    :return: Fecha actual en formato legible en español.
    """
    try:
        now = datetime.now()
        dias_semana = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
        meses = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
                "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]

        dia_semana = dias_semana[now.weekday()]
        mes_nombre = meses[now.month - 1]

        fecha_legible = f"{dia_semana}, {now.day} de {mes_nombre} de {now.year}"
        hora_legible = f"{now.hour:02d}:{now.minute:02d}"

        return f"Hoy es {fecha_legible} y son las {hora_legible}"

    except Exception as e:
        return f"Error al obtener la fecha: {e}"


# Exportar las herramientas
TOOLS = [get_current_date, get_simple_date]