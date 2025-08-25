from typing import List
from langchain_core.documents import Document


def format_citations(docs: List[Document]) -> str:
    """
Formatea las citas de los documentos proporcionados.
    :param docs: Lista de documentos a citar.
    :return: Cadena formateada con las citas.
    """
    lines = []
    for i, d in enumerate(docs, 1):
        meta = d.metadata or {}
        src = meta.get("source", "desconocido")
        page = meta.get("page", "?")
        lines.append(f"[{i}] {src} (p. {page})")
    return "\n".join(lines)