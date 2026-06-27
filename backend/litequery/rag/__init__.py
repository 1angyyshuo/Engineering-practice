"""Embedded vector RAG (numpy cosine over SQLite-stored vectors).

Keeps the stack dependency-free (no chromadb/onnx) and fully deterministic.
The interface mirrors a vector store so Chroma could be dropped in later.
"""
