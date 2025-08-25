from pathlib import Path
from langchain_openai import OpenAIEmbeddings
from langchain_community.vectorstores import FAISS
from langchain_community.document_loaders import PyPDFLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from src.config.config import GUIDE_PATH, INDEX_DIR, EMBEDDING_MODEL, FAISS_INDEX


def build_or_load_retriever(guide_path: str,
                            chunk_size: int = 900,
                            chunk_overlap: int = 150,
                            k: int = 4):
    """
Construye o carga un recuperador FAISS basado en la guía turística. Si el índice ya existe, lo carga;
si no, procesa el PDF, lo divide en chunks y crea el índice.

    :param guide_path: Ruta al archivo PDF de la guía turística.
    :param chunk_size: Tamaño de cada chunk en tokens.
    :param chunk_overlap: Superposición entre chunks en tokens.
    :param k: Número de documentos a recuperar.

    :return: Un objeto retriever configurado.
    """
    embeddings = OpenAIEmbeddings(model=EMBEDDING_MODEL)

    if FAISS_INDEX.exists():
        vs = FAISS.load_local(str(FAISS_INDEX), embeddings, allow_dangerous_deserialization=True)
    else:
        # Carga PDF
        loader = PyPDFLoader(guide_path)
        docs = loader.load()
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size, chunk_overlap=chunk_overlap, add_start_index=True
        )
        chunks = splitter.split_documents(docs)
        vs = FAISS.from_documents(chunks, embeddings)
        vs.save_local(str(FAISS_INDEX))
    # k configurable
    return vs.as_retriever(search_kwargs={"k": k})

retriever = build_or_load_retriever(GUIDE_PATH)
print("Retriever OK ->", GUIDE_PATH)