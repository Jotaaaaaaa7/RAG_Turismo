import os
from langchain_core.messages import AIMessage
from src.graph.build import create_session, chat_step
import src.utils.logging_utils


def run_demo():
    state = create_session()
    tests = [
        "Hola, quiero un plan de 1 día por la ciudad destacada en la guía, con puntos imprescindibles.",
        "¿Qué clima habrá el 2025-09-10? Usa la ubicación principal de la guía.",
        "Perfecto. ¿Y el 2025-09-12 en Barcelona? Dame recomendaciones según la lluvia.",
        "Recuérdame horarios y precios del museo más famoso citado.",

        # Forzamos 3 invocaciones extra a get_weather:
        "Dime el tiempo para 2025-09-15 en 40.4168,-3.7038",
        "Dime el tiempo para 2025-02-30 (fecha inválida, a ver manejo de errores)",
        "Pronóstico para 2025-09-20 en Buenos Aires",
    ]
    for q in tests:
        state = chat_step(state, q)
        print("\nUSER:", q)
        print("ASSISTANT:", state["messages"][-1].content)


def interactive_chat():
    """
    Función para chat interactivo a través de la terminal.
    """
    print("🤖 Asistente de Guía Turística")
    print("Escribe 'salir', 'exit' o 'quit' para terminar la conversación.")
    print("-" * 50)

    state = create_session()

    while True:
        try:
            # Solicitar entrada del usuario
            user_input = input("\n👤 Tú: ").strip()

            # Verificar comandos de salida
            if user_input.lower() in ['salir', 'exit', 'quit', '']:
                print("👋 ¡Hasta luego!")
                break

            # Procesar la entrada del usuario
            state = chat_step(state, user_input)

            # Mostrar respuesta del asistente
            assistant_response = state["messages"][-1].content
            print(f"\n🤖 Asistente: {assistant_response}")

        except KeyboardInterrupt:
            print("\n\n👋 ¡Hasta luego!")
            break
        except Exception as e:
            print(f"\n❌ Error: {e}")
            print("Intenta de nuevo...")




if __name__ == "__main__":
    interactive_chat()
