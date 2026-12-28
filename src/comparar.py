"""Compara las tres búsquedas para una consulta.

Uso: uv run python src/comparar.py "consulta" [usuario] [coleccion]
"""
import sys

from rag.busqueda import abrir_coleccion, buscar
from rag.config import CONFIG_RAG
from rag.embeddings import embeber_consulta

if len(sys.argv) < 2:
    raise SystemExit('Uso: uv run python src/comparar.py "consulta" [usuario] [coleccion]')

consulta = sys.argv[1]
usuario = sys.argv[2] if len(sys.argv) > 2 else "administrador"
nombre = sys.argv[3] if len(sys.argv) > 3 else CONFIG_RAG["busqueda"]["coleccion"]

coleccion = abrir_coleccion(nombre)
vector = embeber_consulta(consulta)   # una sola llamada a Gemini para los tres modos

print(f"Consulta: {consulta}\nUsuario: {usuario} · Colección: {nombre}")
for modo in ("vectorial", "bm25", "hibrida"):
    print(f"\n{modo}:")
    encontrados = buscar(consulta, usuario, k=3, modo=modo, coleccion=coleccion, embeber=lambda _: vector)
    if not encontrados:
        print("  (sin resultados)")
    for posicion, encontrado in enumerate(encontrados, start=1):
        print(f"  {posicion}. {encontrado.fragmento_id} · {encontrado.seccion}")