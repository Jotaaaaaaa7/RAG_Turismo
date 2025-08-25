import json
from pathlib import Path
from datetime import datetime
import logging
import colorlog

from src.config.config import CONV_LOG


def setup_logger(name: str) -> logging.Logger:
    """
    Devuelve el logger usando los colores configurados.
    :param name: nombre del logger
    :return: logger configurado con colores
    """
    # Crear logger específico
    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)

    # Evitar duplicar handlers si ya existen
    if logger.handlers:
        return logger

    # Handler para archivo (sin colores)
    file_handler = logging.FileHandler(CONV_LOG, encoding="utf-8")
    file_handler.setFormatter(logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    ))

    # Handler para consola (con colores)
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(colorlog.ColoredFormatter(
        '%(log_color)s%(levelname)-8s%(reset)s %(name)s - %(message)s',
        log_colors={
            'DEBUG': 'cyan',
            'INFO': 'green',
            'WARNING': 'yellow',
            'ERROR': 'red',
            'CRITICAL': 'red,bg_white'
        }
    ))

    # Añadir handlers
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger


# Configuración del logger principal con colores
logger = logging.getLogger("assistant")
logger.setLevel(logging.DEBUG)

# Handler para archivo (sin colores)
file_handler = logging.FileHandler(CONV_LOG, encoding="utf-8")
file_handler.setFormatter(logging.Formatter("%(message)s"))

# Handler para consola (con colores completos)
console_handler = logging.StreamHandler()
console_handler.setFormatter(colorlog.ColoredFormatter(
    '%(log_color)s%(levelname)-8s %(message)s%(reset)s',
    log_colors={
        'DEBUG': 'cyan',
        'INFO': 'green',
        'WARNING': 'yellow',
        'ERROR': 'red',
        'CRITICAL': 'red,bg_white'
    }
))

# Añadir handlers solo si no existen
if not logger.handlers:
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)


def log_jsonl(path: Path, record: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def log_conversation(path: Path, user_text: str, assistant_text: str, tool_calls=None) -> None:
    rec = {
        "ts": datetime.utcnow().isoformat(),
        "user": user_text,
        "assistant": assistant_text,
        "tool_calls": tool_calls,
    }
    log_jsonl(path, rec)