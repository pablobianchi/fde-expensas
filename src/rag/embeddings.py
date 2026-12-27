"""Embeddings con Gemini: convierte textos en vectores."""
from google import genai
from google.genai import types

from rag.config import CONFIG_RAG

MODELO = CONFIG_RAG["embeddings"]["modelo"]
DIMENSIONES = CONFIG_RAG["embeddings"]["dimensiones"]


def pedir_vectores(textos: list[str]) -> list[list[float]]:
    """Le pide a Gemini un vector por cada texto."""
    cliente = genai.Client(http_options=types.HttpOptions(
        retry_options=types.HttpRetryOptions(attempts=4, initial_delay=2.0)  # espera ante 429 y 503
    ))
    respuesta = cliente.models.embed_content(
        model=MODELO,
        # Un Content por texto: si se pasa la lista de textos sola, Gemini devuelve un único vector para todos.
        contents=[types.Content(parts=[types.Part.from_text(text=texto)]) for texto in textos],
        config=types.EmbedContentConfig(output_dimensionality=DIMENSIONES),
    )
    vectores = [embedding.values for embedding in respuesta.embeddings]
    if len(vectores) != len(textos):
        raise RuntimeError(f"Gemini devolvió {len(vectores)} vectores para {len(textos)} textos")
    return vectores


def embeber_documentos(textos: list[str]) -> list[list[float]]:
    """Cada texto trae el título en la primera línea y el contenido debajo."""
    preparados = []
    for texto in textos:
        titulo, contenido = texto.split("\n", 1)
        preparados.append(f"title: {titulo} | text: {contenido}")  # formato que pide Gemini
    return pedir_vectores(preparados)


def embeber_consulta(consulta: str) -> list[float]:
    return pedir_vectores([f"task: question answering | query: {consulta}"])[0]