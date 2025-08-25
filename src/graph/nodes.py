from typing import Optional
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import ToolNode
from src.config.config import (
    LLM_MODEL, LLM_TEMPERATURE, LLM_TOP_P, LLM_MAX_TOKENS,
    MAX_HISTORY_TOKENS, GUIDE_PATH, INDEX_DIR, EMBEDDING_MODEL
)
from src.utils.tokens import truncate_history
from src.utils.citations import format_citations
from src.rag.ingest import build_or_load_retriever
from .prompts import SYSTEM_PROMPT
from .state import GraphState
from src.tools.weather import TOOLS as WEATHER_TOOLS
from src.tools.get_date import TOOLS as DATE_TOOLS
from src.tools.web_search import TOOLS as WEB_SEARCH_TOOLS

ALL_TOOLS = WEATHER_TOOLS + DATE_TOOLS + WEB_SEARCH_TOOLS

# --- retriever global (persistente)
retriever = build_or_load_retriever(
    guide_path=GUIDE_PATH
)

# --- herramienta LangGraph con todas las herramientas
tool_node = ToolNode(ALL_TOOLS)

# -- Para mejorar la coherencia al reescribir preguntas
rewrite_prompt = ChatPromptTemplate.from_messages([
    ("system", "Convierte el último turno del usuario en una pregunta autosuficiente y breve, con contexto implícito de la conversación. Responde SOLO con la pregunta reescrita."),
    MessagesPlaceholder("messages"),
    ("human", "Reescribe la última petición en una sola pregunta clara.")
])


def make_llm() -> ChatOpenAI:
    return ChatOpenAI(
        model=LLM_MODEL,
        temperature=LLM_TEMPERATURE,
        top_p=LLM_TOP_P,
        max_tokens=LLM_MAX_TOKENS,
    ).bind_tools(ALL_TOOLS)


def node_rewrite_question(state: GraphState) -> GraphState:
    """
Reescribe la última pregunta del usuario para que sea autosuficiente.
    Usa el LLM para reformular la pregunta basándose en el historial de mensajes.
    :param state: Estado actual del grafo.
    :return: Nuevo estado con la pregunta reescrita añadida.
    """
    msgs = truncate_history(list(state["messages"]))
    llm = ChatOpenAI(model=LLM_MODEL, temperature=0.0, max_tokens=128)
    rewritten = llm.invoke(rewrite_prompt.invoke({"messages": msgs})).content.strip()
    new_msgs = msgs + [AIMessage(content=f"(Pregunta condensada para RAG): {rewritten}")]
    return {"messages": new_msgs, "retrieved_docs": state.get("retrieved_docs", []), "citations_text": state.get("citations_text", "")}

def extract_last_user_question(messages: list[BaseMessage]) -> str:
    """
Extrae el contenido del último mensaje del usuario. Si no hay mensajes del usuario, devuelve una cadena vacía.
    :param messages: Secuencia de mensajes.
    :return: Contenido del último mensaje del usuario o cadena vacía.
    """
    for m in reversed(messages):
        if isinstance(m, HumanMessage):
            return m.content if isinstance(m.content, str) else str(m.content)
    return ""

def node_retrieve(state: GraphState) -> GraphState:
    """
Recupera documentos relevantes usando el retriever basado en la última pregunta del usuario reescrita.
    :param state: Estado actual del grafo.
    :return: Nuevo estado con documentos recuperados y texto de citaciones.
    """
    q = extract_last_user_question(state["messages"])
    if not q:
        # fallback: busca en el mensaje de AI "pregunta condensada"
        for m in reversed(state["messages"]):
            if isinstance(m, AIMessage) and "Pregunta condensada" in (m.content or ""):
                q = m.content.split("):", 1)[-1].strip()
                break
    docs = retriever.invoke(q) if q else []
    citations = format_citations(docs) if docs else ""
    return {"messages": state["messages"], "retrieved_docs": docs, "citations_text": citations}



def build_rag_prompt(state: GraphState) -> list[BaseMessage]:
    """
Construye el prompt para RAG combinando el sistema, contexto recuperado, historial truncado y citaciones.
    :param state: Estado actual del grafo.
    :return: Lista de mensajes para el prompt.
    """
    msgs: list[BaseMessage] = []
    msgs.append(SystemMessage(content=SYSTEM_PROMPT))

    # Contexto RAG
    context_blocks = []
    for i, d in enumerate(state["retrieved_docs"], 1):
        page = d.metadata.get("page", "?")
        context_blocks.append(f"[{i}] (p.{page}) {d.page_content}")
    context_text = "\n\n".join(context_blocks) if context_blocks else "No hay contexto."
    msgs.append(AIMessage(content=f"(Contexto RAG)\n{context_text}"))

    # Historial truncado del usuario/AI
    hist = [m for m in state["messages"] if not isinstance(m, SystemMessage)]
    msgs.extend(truncate_history(hist, MAX_HISTORY_TOKENS))

    # Recordatorio de citaciones
    if state["citations_text"]:
        msgs.append(AIMessage(content=f"(Índice de fuentes)\n{state['citations_text']}"))

    return msgs


def node_call_llm(state: GraphState) -> GraphState:
    """
Llama al LLM con el prompt construido para generar la respuesta final.
    :param state: Estado actual del grafo.
    :return: Nuevo estado con la respuesta del LLM añadida.
    """
    llm = make_llm()
    prompt_msgs = build_rag_prompt(state)
    out = llm.invoke(prompt_msgs)
    new_msgs = list(state["messages"]) + [out]
    return {"messages": new_msgs, "retrieved_docs": state["retrieved_docs"], "citations_text": state["citations_text"]}


def route_tools(state: GraphState) -> str:
    """
Decide si llamar a herramientas o terminar la conversación.
Si el último mensaje del AI incluye una llamada a herramienta, retorna "call_tools"; si no, "end".
    :param state: Estado actual del grafo.
    :return: "call_tools" o "end".
    """
    last = state["messages"][-1]
    if isinstance(last, AIMessage) and last.tool_calls:
        return "call_tools"
    return "end"

def after_tools(state: GraphState) -> GraphState:
    """
Después de llamar a herramientas, llama de nuevo al LLM para integrar los resultados en la conversación.
    :param state: Estado actual del grafo.
    :return: Nuevo estado con la respuesta del LLM tras herramientas.
    """
    return node_call_llm(state)