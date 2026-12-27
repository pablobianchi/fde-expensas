"""Un solo comando para la ingesta. Se corre con: uv run python src/ingestar.py"""
import json
import os

from rag.config import CONFIG_RAG, RAIZ
from rag.ingesta import ingestar

if not os.getenv("GEMINI_API_KEY"):
    raise SystemExit("Falta GEMINI_API_KEY en .env")

for nombre in CONFIG_RAG["fragmentado"]:
    coleccion = ingestar(RAIZ / CONFIG_RAG["carpeta_documentos"], nombre)
    print(f"Colección '{nombre}': {coleccion.count()} fragmentos guardados")

print("\nMetadatos de un fragmento:")
ejemplo = coleccion.get(ids=["ficha_encargado_CONS-0001#2"])
print(json.dumps(ejemplo["metadatas"][0], indent=2, ensure_ascii=False))