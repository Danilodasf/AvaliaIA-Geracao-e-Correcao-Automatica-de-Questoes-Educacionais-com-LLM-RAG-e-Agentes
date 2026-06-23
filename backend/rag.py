"""
rag.py
Gerencia o banco vetorial (ChromaDB) e embeddings locais (all-MiniLM-L6-v2).
"""

import chromadb
from chromadb.utils import embedding_functions

CHROMA_PATH = "./chroma_db"

# Embeddings rodando localmente via sentence-transformers
embedding_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
    model_name="all-MiniLM-L6-v2"
)

_client = chromadb.PersistentClient(path=CHROMA_PATH)


def _get_collection(name: str, reset: bool = False):
    """Retorna ou cria uma coleção. reset=True apaga e recria."""
    if reset:
        try:
            _client.delete_collection(name)
        except Exception:
            pass
    return _client.get_or_create_collection(name=name, embedding_function=embedding_fn)


def index_chunks(chunks: list[str], collection: str = "geral", reset: bool = True) -> int:
    """Indexa os chunks na coleção indicada. Retorna a quantidade indexada."""
    col = _get_collection(collection, reset=reset)
    ids       = [f"chunk_{i}" for i in range(len(chunks))]
    metadatas = [{"chunk_index": i} for i in range(len(chunks))]
    col.add(ids=ids, documents=chunks, metadatas=metadatas)
    return len(chunks)


def retrieve(query: str, collection: str = "geral", k: int = 3) -> list[str]:
    """Busca os k chunks mais relevantes para a query."""
    col = _get_collection(collection)
    if col.count() == 0:
        return []
    results = col.query(query_texts=[query], n_results=min(k, col.count()))
    return results["documents"][0] if results["documents"] else []


def get_all_chunks(collection: str = "geral") -> list[str]:
    """Retorna todos os chunks de uma coleção."""
    col = _get_collection(collection)
    if col.count() == 0:
        return []
    return col.get()["documents"]


def list_collections() -> list[str]:
    """Lista todas as coleções existentes no banco vetorial."""
    return [c.name for c in _client.list_collections()]
