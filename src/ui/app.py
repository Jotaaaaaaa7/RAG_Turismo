import streamlit as st
import requests
import json
import time
from typing import Dict, List, Optional, Any
from datetime import datetime
from pathlib import Path
import re

# === st-chat (fallback a st.chat_message si no está instalado) ===
from streamlit_chat import message as chat_bubble
_using_st_chat = True

# =========== Utilidades de archivos (data/chats_history) ===========

def _slugify(text: str) -> str:
    text = text.strip().lower()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"\s+", "-", text)
    text = re.sub(r"-{2,}", "-", text)
    return text[:60] if text else "chat"

def _chats_dir() -> Path:
    here = Path(__file__).resolve()
    candidates = [
        here.parents[2] / "data" / "chats_history",  # típico: src/ui/app.py -> ../../data/chats_history
        here.parents[1] / "data" / "chats_history",  # por si está en src/app.py
        Path.cwd() / "data" / "chats_history",       # fallback
    ]
    for p in candidates:
        if (p.parent).exists():
            p.mkdir(parents=True, exist_ok=True)
            return p
    p = Path.cwd() / "data" / "chats_history"
    p.mkdir(parents=True, exist_ok=True)
    return p

def list_saved_conversations() -> List[Dict[str, Any]]:
    items = []
    for f in sorted(_chats_dir().glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
        try:
            with f.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
            items.append({
                "path": f,
                "filename": f.name,
                "turns_count": len(data.get("turns", [])),
                "saved_at": data.get("saved_at") or f.stat().st_mtime
            })
        except Exception:
            items.append({
                "path": f, "filename": f.name, "turns_count": 0, "saved_at": f.stat().st_mtime
            })
    return items

def save_current_conversation_to_json():
    if not st.session_state.active_session_id:
        st.error("No hay sesión activa para guardar")
        return

    # Usar el nombre personalizado o generar uno por defecto
    if st.session_state.conversation_name.strip():
        filename = f"{_slugify(st.session_state.conversation_name)}.json"
    else:
        session_id = st.session_state.active_session_id
        hint = ""
        if st.session_state.turns:
            first = st.session_state.turns[0].get("user", "")
            if first:
                hint = "_" + _slugify(first)[:30]
        filename = f"{session_id[:8]}{hint}.json"

    path = _chats_dir() / filename

    payload = {
        "turns": st.session_state.turns,
        "base_url": st.session_state.base_url,
        "active_session_id": st.session_state.active_session_id,
        "conversation_name": st.session_state.conversation_name,
        "export_timestamp": time.time(),
        "saved_at": time.time(),
    }

    with path.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, ensure_ascii=False)
    st.toast(f"Conversación guardada: {path.name}")

def delete_saved_conversation(path_str: str):
    p = Path(path_str)
    if p.exists():
        p.unlink()
        st.toast("Conversación eliminada")

def load_saved_conversation(path_str: str):
    try:
        path = Path(path_str)
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        st.session_state.turns = data.get("turns", [])
        st.session_state.base_url = data.get("base_url", st.session_state.base_url)
        st.session_state.active_session_id = data.get("active_session_id")
        st.session_state.conversation_name = data.get("conversation_name", "")
        st.toast(f"Conversación cargada: {path.name}")
        st.rerun()
    except Exception as e:
        st.error(f"Error al cargar conversación: {str(e)}")

# =========== Config de página ===========

st.set_page_config(
    page_title="Chat API Client",
    page_icon="💬",
    layout="wide",
    initial_sidebar_state="expanded"
)

# =========== Estado ===========

def init_session_state():
    if 'base_url' not in st.session_state:
        st.session_state.base_url = "http://127.0.0.1:8000"
    if 'active_session_id' not in st.session_state:
        st.session_state.active_session_id = None
    if 'turns' not in st.session_state:
        st.session_state.turns = []
    if 'sessions_cache' not in st.session_state:
        st.session_state.sessions_cache = {}
    if 'health_status' not in st.session_state:
        st.session_state.health_status = {}
    if 'autorefresh_enabled' not in st.session_state:
        st.session_state.autorefresh_enabled = False
    if 'awaiting_response' not in st.session_state:
        st.session_state.awaiting_response = False
    if 'pending_user_msg' not in st.session_state:
        st.session_state.pending_user_msg = None
    if 'conversation_name' not in st.session_state:
        st.session_state.conversation_name = ""

init_session_state()

# =========== API helpers ===========

def api_health(base_url: str) -> Dict[str, Any]:
    try:
        response = requests.get(f"{base_url}/health", timeout=30)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        st.error(f"Error al consultar salud del servidor: {str(e)}")
        return {"status": "error", "timestamp": time.time(), "active_sessions": 0}

def api_new_session(base_url: str) -> Optional[str]:
    try:
        response = requests.post(f"{base_url}/session/new", timeout=30)
        response.raise_for_status()
        data = response.json()
        return data.get("session_id")
    except Exception as e:
        st.error(f"Error al crear nueva sesión: {str(e)}")
        return None

def api_chat(base_url: str, session_id: str, message: str) -> Optional[Dict[str, Any]]:
    try:
        payload = {"message": message, "session_id": session_id}
        response = requests.post(f"{base_url}/chat", json=payload, timeout=30)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        st.error(f"Error en chat: {str(e)}")
        return None

def api_get_session(base_url: str, session_id: str) -> Optional[Dict[str, Any]]:
    try:
        response = requests.get(f"{base_url}/session/{session_id}", timeout=30)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        st.error(f"Error al obtener sesión: {str(e)}")
        return None

def api_get_sessions(base_url: str) -> Optional[Dict[str, Any]]:
    try:
        response = requests.get(f"{base_url}/sessions", timeout=30)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        st.error(f"Error al listar sesiones: {str(e)}")
        return None

def api_delete_session(base_url: str, session_id: str) -> bool:
    try:
        response = requests.delete(f"{base_url}/session/{session_id}", timeout=30)
        response.raise_for_status()
        return True
    except Exception as e:
        st.error(f"Error al eliminar sesión: {str(e)}")
        return False

# =========== Render helpers ===========

def parse_tools(tools_string: str) -> List[str]:
    if not tools_string:
        return []
    tools = [tool.strip() for tool in tools_string.split(",")]
    return [tool for tool in tools if tool]

def parse_citations(text: str) -> tuple[str, List[str]]:
    if "Fuentes:" not in text:
        return text, []
    parts = text.split("Fuentes:", 1)
    main_text = parts[0].strip()
    sources_text = parts[1].strip()
    sources = []
    for line in sources_text.split('\n'):
        line = line.strip()
        if line:
            sources.append(line)
    return main_text, sources

def render_tools_and_latencies(turn: Dict[str, Any]):
    if turn.get("tools_used"):
        st.markdown("**Herramientas:**")
        tools = turn["tools_used"]
        cols = st.columns(len(tools))
        for i, tool in enumerate(tools):
            with cols[i]:
                st.markdown(
                    "<span style='background-color: #1f77b4; color: white; padding: 2px 8px; border-radius: 12px; font-size: 12px;'>"
                    f"{tool}</span>",
                    unsafe_allow_html=True
                )


# =========== Sidebar ===========

def render_sidebar():
    with st.sidebar:
        st.header("🔧 Configuración")

        st.session_state.base_url = st.text_input(
            "Base URL",
            value=st.session_state.base_url,
            help="URL base del servidor de API"
        )

        st.markdown("---")
        if st.button("🆕 Nuevo Chat"):
            session_id = api_new_session(st.session_state.base_url)
            if session_id:
                st.session_state.active_session_id = session_id
                st.session_state.turns = []
                st.session_state.conversation_name = ""  # Limpiar nombre
                st.success(f"Nueva sesión creada: {session_id}")
                st.rerun()

        st.subheader("💾 Conversaciones")
        saved = list_saved_conversations()
        if not saved:
            st.info("No hay conversaciones guardadas.")
        else:
            for item in saved:
                cols = st.columns([3, 1, 1, 1])
                cols[0].markdown(f"**{item['filename']}**")
                cols[1].caption(f"{item['turns_count']} msgs")
                with cols[2]:
                    if st.button("📂", key=f"load_{item['filename']}", help="Cargar conversación"):
                        load_saved_conversation(str(item["path"]))
                with cols[3]:
                    if st.button("🗑️", key=f"del_{item['filename']}", help="Eliminar archivo"):
                        delete_saved_conversation(str(item["path"]))
                        st.rerun()

# =========== Pestañas ===========

def render_chat_tab():
    if st.session_state.active_session_id:
        # Auto-rellenar nombre después del primer mensaje
        if st.session_state.turns and not st.session_state.conversation_name:
            first_msg = st.session_state.turns[0].get("user", "")
            st.session_state.conversation_name = _slugify(first_msg)[:30]

        conversation_name = st.text_input(
            "Nombre:",
            value=st.session_state.conversation_name,
            placeholder="Nombre de la conversación",
            key="conv_name_input"
        )
        st.session_state.conversation_name = conversation_name

        col1, col2 = st.columns([1, 1])

        with col1:
            if st.button("💾 Guardar"):
                save_current_conversation_to_json()

        with col2:
            if st.button("🧹 Limpiar"):
                st.session_state.turns = []
                st.session_state.conversation_name = ""
                st.rerun()

        st.divider()

    # 1) Historial completo con st-chat
    for i, turn in enumerate(st.session_state.turns):
        chat_bubble(turn["user"], is_user=True, key=f"user_{i}", avatar_style="pixel-art")
        main_text, sources = parse_citations(turn["assistant"])
        chat_bubble(main_text, is_user=False, key=f"ai_{i}", avatar_style="bottts")
        if sources:
            st.markdown("**Fuentes:**")
            for s in sources:
                if s.startswith("http"):
                    st.markdown(f"- [{s}]({s})")
                else:
                    st.markdown(f"- {s}")
        render_tools_and_latencies(turn)

    # 2) Flujo user -> spinner -> IA (renderizando el user con st-chat primero)
    if st.session_state.awaiting_response and st.session_state.pending_user_msg:
        pending = st.session_state.pending_user_msg
        chat_bubble(pending, is_user=True, key=f"pending_user", avatar_style="big-smile")

        # Crear sesión si falta
        if not st.session_state.active_session_id:
            with st.spinner("Creando nueva sesión..."):
                session_id = api_new_session(st.session_state.base_url)
                if session_id:
                    st.session_state.active_session_id = session_id
                else:
                    st.error("No se pudo crear la sesión")
                    st.session_state.awaiting_response = False
                    st.session_state.pending_user_msg = None
                    st.rerun()
                    return

        start_time = time.time()
        with st.spinner("Esperando respuesta..."):
            response = api_chat(st.session_state.base_url, st.session_state.active_session_id, pending)

        client_latency = int((time.time() - start_time) * 1000)

        if response:
            assistant_text = response.get("response", "")
            tools_used = parse_tools(response.get("tools_used", ""))

            st.session_state.turns.append({
                "user": pending,
                "assistant": assistant_text,
                "server_latency_ms": response.get("latency_ms", 0),
                "client_latency_ms": client_latency,
                "has_citations": response.get("has_citations", False),
                "tools_used": tools_used,
                "timestamp": time.time()
            })
        else:
            st.session_state.turns.append({
                "user": pending,
                "assistant": "⚠️ No se pudo obtener la respuesta de la IA.",
                "server_latency_ms": 0,
                "client_latency_ms": client_latency,
                "has_citations": False,
                "tools_used": [],
                "timestamp": time.time()
            })

        st.session_state.awaiting_response = False
        st.session_state.pending_user_msg = None
        st.rerun()

    # 3) Input
    prompt = st.chat_input("Escribe tu mensaje...", disabled=st.session_state.awaiting_response)
    if prompt:
        st.session_state.pending_user_msg = prompt
        st.session_state.awaiting_response = True
        st.rerun()


# =========== Main ===========

def main():
    if st.session_state.autorefresh_enabled:
        time.sleep(5)
        st.rerun()

    render_sidebar()

    st.title("🧿 Asistente de Turismo")
    if st.session_state.active_session_id:
        col1, col2 = st.columns([3, 1])
        with col1:
            st.info(f"🎯 **Sesión activa:** `{st.session_state.active_session_id}`")
        with col2:
            if st.button("📋 Copiar ID"):
                st.toast("ID copiado al portapapeles")

    render_chat_tab()


if __name__ == "__main__":
    main()
