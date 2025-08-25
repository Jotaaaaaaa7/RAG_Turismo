from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Dict, Any, Optional
import uvicorn
import time
from src.graph.build import create_session, chat_step
from src.utils.logging_utils import setup_logger



app = FastAPI(
    title="Asistente de Viajes API",
    description="API REST para interactuar con el asistente de viajes",
    version="1.0.0"
)

# Configurar CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

logger = setup_logger(__name__)

# Modelos Pydantic
class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None

class ChatResponse(BaseModel):
    response: str
    session_id: str
    latency_ms: int
    has_citations: bool
    tools_used: str

class SessionRequest(BaseModel):
    session_id: Optional[str] = None

# Almacén en memoria para sesiones (en producción usar Redis/DB)
sessions: Dict[str, Any] = {}

def generate_session_id() -> str:
    """Genera un ID único para la sesión"""
    import uuid
    return str(uuid.uuid4())

def contains_citations(msg: str) -> bool:
    """Verifica si el mensaje contiene citas"""
    return "Fuentes:" in (msg or "")

def check_tool_usage(session_state) -> str:
    """Verifica qué herramientas se usaron en la sesión"""
    messages = session_state.get("messages", [])
    tools_used = []

    for message in messages:
        if hasattr(message, "tool_calls") and getattr(message, "tool_calls", None):
            for tool_call in message.tool_calls:
                if hasattr(tool_call, "name"):
                    tools_used.append(tool_call.name)

        if hasattr(message, "name") and message.__class__.__name__ == "ToolMessage":
            tools_used.append(message.name)

    return ", ".join(set(tools_used)) if tools_used else ""

@app.get("/")
async def root():
    """Endpoint raíz con información de la API"""
    return {
        "message": "API del Asistente de Viajes",
        "version": "1.0.0",
        "endpoints": {
            "chat": "/chat",
            "new_session": "/session/new",
            "get_session": "/session/{session_id}",
            "get_all_sessions": "/sessions",  # Nueva ruta
            "delete_session": "/session/{session_id}",
            "health": "/health"
        }
    }

@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """Endpoint principal para chatear con el asistente"""
    try:
        start_time = time.time()

        # Obtener o crear sesión
        session_id = request.session_id
        if not session_id or session_id not in sessions:
            session_id = generate_session_id()
            sessions[session_id] = create_session()
            logger.info(f"Nueva sesión creada: {session_id}")

        # Procesar mensaje
        session_state = sessions[session_id]
        updated_state = chat_step(session_state, request.message)
        sessions[session_id] = updated_state

        # Obtener respuesta del asistente
        ai_response = updated_state["messages"][-1].content

        # Calcular métricas
        latency_ms = int((time.time() - start_time) * 1000)
        has_citations = contains_citations(ai_response)
        tools_used = check_tool_usage(updated_state)

        logger.info(f"Mensaje procesado en sesión {session_id}: {latency_ms}ms")

        return ChatResponse(
            response=ai_response,
            session_id=session_id,
            latency_ms=latency_ms,
            has_citations=has_citations,
            tools_used=tools_used
        )

    except Exception as e:
        logger.error(f"Error en chat: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error procesando mensaje: {str(e)}")

@app.post("/session/new")
async def new_session():
    """Crear una nueva sesión de chat"""
    try:
        session_id = generate_session_id()
        sessions[session_id] = create_session()
        logger.info(f"Nueva sesión creada: {session_id}")

        return {
            "session_id": session_id,
            "message": "Nueva sesión creada exitosamente"
        }
    except Exception as e:
        logger.error(f"Error creando sesión: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error creando sesión: {str(e)}")

@app.get("/session/{session_id}")
async def get_session(session_id: str):
    """Obtener información de una sesión específica"""
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Sesión no encontrada")

    session_state = sessions[session_id]
    messages = session_state.get("messages", [])

    return {
        "session_id": session_id,
        "message_count": len(messages),
        "tools_used": check_tool_usage(session_state),
        "last_updated": time.time()
    }

@app.delete("/session/{session_id}")
async def delete_session(session_id: str):
    """Eliminar una sesión específica"""
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Sesión no encontrada")

    del sessions[session_id]
    logger.info(f"Sesión eliminada: {session_id}")

    return {"message": f"Sesión {session_id} eliminada exitosamente"}


@app.get("/sessions")
async def get_all_sessions():
    """Obtener información de todas las sesiones activas"""
    try:
        if not sessions:
            return {
                "total_sessions": 0,
                "sessions": [],
                "message": "No hay sesiones activas"
            }

        sessions_info = []

        for session_id, session_state in sessions.items():
            messages = session_state.get("messages", [])

            # Obtener el último mensaje del usuario y del asistente
            last_user_message = None
            last_ai_message = None

            for message in reversed(messages):
                if hasattr(message, 'type'):
                    if message.type == "human" and last_user_message is None:
                        last_user_message = message.content
                    elif message.type == "ai" and last_ai_message is None:
                        last_ai_message = message.content

                if last_user_message and last_ai_message:
                    break

            session_info = {
                "session_id": session_id,
                "message_count": len(messages),
                "tools_used": check_tool_usage(session_state),
                "last_user_message": last_user_message or "Sin mensajes del usuario",
                "last_ai_response": last_ai_message or "Sin respuestas del asistente",
                "has_activity": len(messages) > 0
            }

            sessions_info.append(session_info)

        # Ordenar por número de mensajes (sesiones más activas primero)
        sessions_info.sort(key=lambda x: x["message_count"], reverse=True)

        return {
            "total_sessions": len(sessions),
            "active_sessions": len([s for s in sessions_info if s["has_activity"]]),
            "sessions": sessions_info,
            "timestamp": time.time()
        }

    except Exception as e:
        logger.error(f"Error obteniendo sesiones: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error obteniendo sesiones: {str(e)}")

@app.get("/health")
async def health_check():
    """Endpoint de verificación de salud"""
    return {
        "status": "healthy",
        "timestamp": time.time(),
        "active_sessions": len(sessions)
    }





if __name__ == "__main__":
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=8000,
        reload=True,
        log_level="info"
    )

    # uvicorn src.api.api_config:app --host 127.0.0.1 --port 8000 --reload