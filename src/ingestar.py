"""Un solo comando para la ingesta. Se corre con: uv run python src/ingestar.py"""
import tomllib
from pathlib import Path

from rag.ingesta import armar_fragmentos, leer_carpeta

RAIZ = Path(__file__).resolve().parent.parent

with open(RAIZ / "config.toml", "rb") as archivo:
    CONFIG_RAG = tomllib.load(archivo)["rag"]

documentos = leer_carpeta(RAIZ / CONFIG_RAG["carpeta_documentos"])

for nombre, medidas in CONFIG_RAG["fragmentado"].items():
    print(f"== {nombre}: {medidas['tamano']} caracteres, solapamiento {medidas['solapamiento']} ==")
    total = 0
    for doc in documentos:
        fragmentos = armar_fragmentos(doc, medidas["tamano"], medidas["solapamiento"])
        total = total + len(fragmentos)
        print(f"{doc.id:<32} fragmentos={len(fragmentos)}")
        if doc.id == "reglas_gasto_CONS-0001":
            ejemplo = [f for f in fragmentos if f.seccion.startswith("Regla 4")]
    print(f"Total: {total}\n")
    for fragmento in ejemplo:
        print(f"[{fragmento.id}] {fragmento.texto}\n")