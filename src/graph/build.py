from langgraph.graph import StateGraph, END
from langchain_core.messages import SystemMessage, AIMessage
from .state import GraphState
from .prompts import SYSTEM_PROMPT
from .nodes import (
    node_rewrite_question, node_retrieve, node_call_llm,
    route_tools, after_tools, tool_node
)
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage, ToolMessage
from src.utils.logging_utils import log_conversation, CONV_LOG

def build_graph() -> StateGraph:
    graph = StateGraph(GraphState)
    graph.add_node("rewrite_question", node_rewrite_question)
    graph.add_node("retrieve", node_retrieve)
    graph.add_node("call_llm", node_call_llm)
    graph.add_node("call_tools", tool_node)
    graph.set_entry_point("rewrite_question")
    graph.add_edge("rewrite_question", "retrieve")
    graph.add_edge("retrieve", "call_llm")
    graph.add_conditional_edges("call_llm", route_tools, {
        "call_tools": "call_tools",
        "end": END
    })
    graph.add_edge("call_tools", "call_llm")
    return graph

compiled = build_graph().compile()


def create_session() -> GraphState:
    """
    Crea una nueva sesión de chat con el mensaje del sistema inicial.
    :return: Estado inicial del grafo.
    """
    return {"messages": [SystemMessage(content=SYSTEM_PROMPT)], "retrieved_docs": [], "citations_text": ""}

def chat_step(state: GraphState, user_text: str) -> GraphState:
    """
    Un único turno de chat (prueba incorrecta).
    :param state: Estado actual del grafo.
    :param user_text: Texto del usuario.
    :return: Nuevo estado del grafo.
    """

    new_state = compiled.invoke({**state, "messages": state["messages"] + [HumanMessage(content=user_text)]})

    # Log del turno
    last = new_state["messages"][-1]
    assistant_text = getattr(last, "content", "")
    tool_calls = getattr(last, "tool_calls", None)
    log_conversation(CONV_LOG, user_text, assistant_text, tool_calls)
    return new_state

