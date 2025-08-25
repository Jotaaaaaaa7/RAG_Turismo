import requests
import json

BASE_URL = "http://localhost:8000"

def test_api():
    try:
        # Verificar si la API está funcionando
        print("🔍 Verificando conexión con la API...")
        health_response = requests.get(f"{BASE_URL}/health", timeout=5)

        if health_response.status_code != 200:
            print(f"❌ Error: API no responde correctamente. Status: {health_response.status_code}")
            print(f"Respuesta: {health_response.text}")
            return

        print("✅ API está funcionando")

        # Crear nueva sesión
        print("\n📝 Creando nueva sesión...")
        response = requests.post(f"{BASE_URL}/session/new", timeout=10)

        if response.status_code != 200:
            print(f"❌ Error creando sesión. Status: {response.status_code}")
            print(f"Respuesta: {response.text}")
            return

        session_data = response.json()
        session_id = session_data["session_id"]
        print(f"✅ Sesión creada: {session_id}")

        # Enviar mensajes
        messages = [
            "Hola, soy un turista que visita España",
            "Dame un itinerario de 1 día en Madrid",
            "¿Qué tiempo hará mañana?"
        ]

        for i, msg in enumerate(messages, 1):
            print(f"\n📤 Enviando mensaje {i}/{len(messages)}")
            response = requests.post(
                f"{BASE_URL}/chat",
                json={"message": msg, "session_id": session_id},
                timeout=30
            )

            if response.status_code == 200:
                data = response.json()
                print(f"👤 Usuario: {msg}")
                print(f"🤖 Asistente: {data['response'][:200]}{'...' if len(data['response']) > 200 else ''}")
                print(f"⏱️ Latencia: {data['latency_ms']}ms")
                print(f"📚 Citas: {'Sí' if data['has_citations'] else 'No'}")
                print(f"🔧 Herramientas: {data['tools_used'] or 'Ninguna'}")
            else:
                print(f"❌ Error en mensaje {i}. Status: {response.status_code}")
                print(f"Respuesta: {response.text}")

    except requests.exceptions.ConnectionError:
        print("❌ Error: No se puede conectar a la API.")
        print("🔧 Solución: Asegúrate de que la API esté ejecutándose en http://localhost:8000")
        print("   Ejecuta: uvicorn src.api.api_config:app --host 0.0.0.0 --port 8000 --reload")

    except requests.exceptions.Timeout:
        print("❌ Error: La API tardó demasiado en responder.")

    except requests.exceptions.JSONDecodeError as e:
        print(f"❌ Error: Respuesta no es JSON válido: {e}")
        print(f"Respuesta recibida: {response.text}")

    except Exception as e:
        print(f"❌ Error inesperado: {e}")

if __name__ == "__main__":
    test_api()