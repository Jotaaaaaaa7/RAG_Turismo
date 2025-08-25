from typing import List
from typing_extensions import TypedDict, Annotated
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages
from langchain_core.documents import Document

class GraphState(TypedDict):
    """
Estado del grafo que incluye mensajes, documentos recuperados y texto de citaciones.
    """
    messages: Annotated[list[BaseMessage], add_messages]
    retrieved_docs: List[Document]
    citations_text: str