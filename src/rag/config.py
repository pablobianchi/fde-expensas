"""Configuración del RAG: parámetros en config.toml, clave en .env."""
import tomllib
from pathlib import Path

from dotenv import load_dotenv

# config.py está en src/rag/, así que la raíz del repo queda tres niveles arriba.
RAIZ = Path(__file__).resolve().parent.parent.parent

load_dotenv(RAIZ / ".env")  # pasa GEMINI_API_KEY al entorno

with open(RAIZ / "config.toml", "rb") as archivo:
    CONFIG_RAG = tomllib.load(archivo)["rag"]