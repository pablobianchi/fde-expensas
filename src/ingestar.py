"""Un solo comando para la ingesta. Se corre con: uv run python src/ingestar.py"""
from pathlib import Path

from rag.ingesta import dividir_secciones, leer_carpeta

RAIZ = Path(__file__).resolve().parent.parent

for doc in leer_carpeta(RAIZ / "documentos"):
    roles = ", ".join(rol.value for rol in doc.roles)
    print(f"{doc.id:<32} {doc.consorcio_id}  roles=[{roles}]  secciones={len(dividir_secciones(doc.texto))}")