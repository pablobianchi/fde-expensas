"""Hace una pregunta al RAG. Uso: uv run python src/preguntar.py "consulta" [usuario]"""
import json
import sys

from rag.respuesta import responder

if len(sys.argv) < 2:
    raise SystemExit('Uso: uv run python src/preguntar.py "consulta" [usuario]')

usuario = sys.argv[2] if len(sys.argv) > 2 else "administrador"
print(f"Usuario: {usuario}\nConsulta: {sys.argv[1]}")
print(json.dumps(responder({"usuario": usuario, "consulta": sys.argv[1]}), indent=2, ensure_ascii=False))