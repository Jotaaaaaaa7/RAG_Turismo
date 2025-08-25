# Asistente Turístico — LangGraph + RAG + Function Calling

Aplicación de IA Generativa (Chatbot) que utiliza LangGraph, RAG (Recuperación Augmentada por Recuperación) y Function 
Calling para proporcionar recomendaciones turísticas personalizadas, realizar búsquedas en web y consultar datos meteorológicos, 
con contexto de la fecha y hora actual.

Desde la aplicación se pùeden guardar conversaciones de manera local en formato JSON.

### Ejecución del Proyecto

```
uv init
uv venv
source .venv/bin/activate
uv add -r requirements.txt
```

Lanzar la API
````
uvicorn src.api.api_config:app --host 127.0.0.1 --port 8000 --reload
````

Lanzar la UI
```
streamlit run src/ui/app.py
```

### Ejemplo de archivo de configuración `.env`

```
OPENAI_API_KEY=
LANGCHAIN_API_KEY=
LANGCHAIN_TRACING_V2=true
LANGCHAIN_PROJECT=
TAVILY_API_KEY=

LLM_MODEL=gpt-4o-mini
LLM_TEMPERATURE=0.2
LLM_TOP_P=1.0
LLM_MAX_TOKENS=500
EMBEDDING_MODEL=text-embedding-3-large
GUIDE_PATH=./data/guia_turistica.pdf
MAX_HISTORY_TOKENS=2200

PYTHONPATH=C:\...\...\...\...\...\Entrega Final\src
```