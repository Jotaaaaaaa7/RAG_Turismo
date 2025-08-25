import json
import time
from pathlib import Path
import matplotlib.pyplot as plt
from src.graph.build import create_session, chat_step
from src.config.config import LOGS_DIR

EVAL_SET = [
    # {"id": "plan-1dia", "user": "Dame un itinerario de 1 día con comida local."},
    # {"id": "horarios-museo", "user": "¿Cuáles son los horarios del museo X citado en la guía?"},
    # {"id": "meteo-1", "user": "Pronóstico del 2025-09-12 para la ciudad principal."},
    {"id": "meteo-2", "user": "¿Qué me recomiendas visitar en Lorca si voy 2 días en noviembre?"},
]

def contains_citations(msg: str) -> bool:
    return "Fuentes:" in (msg or "")

def check_tool_usage(session_state) -> str:
    """
    Verifica si se usaron herramientas en toda la sesión y devuelve cuál.
    """
    messages = session_state.get("messages", [])
    tools_used = []

    for message in messages:
        # Verificar tool_calls en el mensaje
        if hasattr(message, "tool_calls") and getattr(message, "tool_calls", None):
            for tool_call in message.tool_calls:
                if hasattr(tool_call, "name"):
                    tools_used.append(tool_call.name)

        # Verificar si es un mensaje de herramienta (ToolMessage)
        if hasattr(message, "name") and message.__class__.__name__ == "ToolMessage":
            tools_used.append(message.name)

    return ", ".join(set(tools_used)) if tools_used else ""

def run_eval():
    """
    Ejecuta la suite de evaluación, midiendo latencia y uso de citas/herramientas.
    :return: None
    """
    results = []

    print("=== INICIANDO EVALUACIÓN ===\n")

    for i, ex in enumerate(EVAL_SET, 1):
        print(f"📋 TEST {i}/{len(EVAL_SET)} - ID: {ex['id']}")
        print(f"👤 INPUT: {ex['user']}")
        print("⏳ Procesando...")

        # Crear nueva sesión para cada test
        st = create_session()

        t0 = time.time()
        st = chat_step(st, ex["user"])
        ai = st["messages"][-1].content
        dur = time.time() - t0

        has_cite = contains_citations(ai)
        tools_used = check_tool_usage(st)

        print(f"🤖 RESPUESTA: {ai}")
        print(f"⏱️  Latencia: {dur:.3f}s | 📚 Citas: {'Sí' if has_cite else 'No'} | 🔧 Herramientas: {f'Sí ({tools_used})' if tools_used else 'No'}")
        print("-" * 80)
        print()

        results.append({
            "id": ex["id"],
            "latency_s": round(dur, 3),
            "citations": has_cite,
            "tool_calls_in_last": bool(tools_used),
            "tools_used": tools_used,
            "input": ex["user"],
            "response": ai
        })

    print("=== RESUMEN FINAL ===")
    out = {"results": results}
    print(json.dumps(out, indent=2, ensure_ascii=False))

    # Visualización
    latencies = [r["latency_s"] for r in results]
    ids = [r["id"] for r in results]
    fig_path = LOGS_DIR / "eval_latencies.png"
    import matplotlib
    matplotlib.use("Agg")
    plt.figure(figsize=(6,3))
    plt.title("Latencia por prompt (s)")
    plt.bar(ids, latencies, color="#1f77b4")
    plt.xticks(rotation=20)
    plt.ylabel("s")
    plt.tight_layout()
    plt.savefig(fig_path, dpi=150)
    print(f"📊 Gráfico guardado en {fig_path}")

if __name__ == "__main__":
    run_eval()