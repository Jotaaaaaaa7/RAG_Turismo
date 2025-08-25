import tiktoken
from langchain_core.messages import BaseMessage
from langchain_core.messages import BaseMessage, SystemMessage
from src.config.config import LLM_MAX_TOKENS


ENCODING = tiktoken.get_encoding("cl100k_base")

def count_tokens(text: str) -> int:
    """
Cuenta los tokens en un texto dado usando el codificador especificado.
    :param text: Texto a tokenizar.
    :return: Número de tokens.
    """
    return len(ENCODING.encode(text or ""))

def estimate_messages_tokens(messages: list[BaseMessage]) -> int:
    """
Estima el número de tokens en una secuencia de mensajes.
    :param messages: Lista de mensajes a evaluar.
    :return: Número total de tokens en los mensajes.
    """
    total = 0
    for m in messages:
        content = m.content if isinstance(m.content, str) else str(m.content)
        total += count_tokens(content)
    return total

def truncate_history(messages: list[BaseMessage],
                     max_history_tokens: int = LLM_MAX_TOKENS) -> list[BaseMessage]:
    """
    Recorta el historial de mensajes para que no exceda el límite de tokens.

    :param messages: Lista de mensajes a recortar.
    :param max_history_tokens: Límite máximo de tokens para el historial.
    :return: Lista de mensajes recortada.
    """

    if not messages:
        return messages

    # Conserva el último System (si existe) y recorta del principio del historial humano/AI.
    system_msgs = [m for m in messages if isinstance(m, SystemMessage)]
    others = [m for m in messages if not isinstance(m, SystemMessage)]
    if system_msgs:
        sys = system_msgs[0]
        base = [sys] + others
    else:
        base = others

    while estimate_messages_tokens(base) > max_history_tokens and len(base) > 2:
        # elimina el segundo mensaje (el primero es system si existe)
        base.pop(1)
    return base
