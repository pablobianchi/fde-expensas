import json
import time

from pydantic import ValidationError

from pathlib import Path

# CONTRATO DE DATOS
from contratos import Entrada, Salida, Canal

# LLM
from dotenv import load_dotenv
from google import genai
from google.genai import types

import tomllib

# Carpeta raíz del repo: motor.py está en src/, así que subimos dos niveles.
RAIZ = Path(__file__).resolve().parent.parent
CARPETA_PROMPTS = RAIZ / "prompts"

# API KEY LLM
load_dotenv(RAIZ / ".env")          # pasa GEMINI_API_KEY al entorno

with open(RAIZ / "config.toml", "rb") as archivo:
    CONFIG = tomllib.load(archivo)

DATOS_PROVEEDOR = CONFIG["proveedores"][CONFIG["proveedor"]]
MODELO = DATOS_PROVEEDOR["modelo"]
PRECIO_ENTRADA = DATOS_PROVEEDOR["precio_entrada"]
PRECIO_SALIDA = DATOS_PROVEEDOR["precio_salida"]

# Prompt de sistema: se lee una vez y se completa con el esquema de Salida.
SISTEMA = (CARPETA_PROMPTS / CONFIG["prompt_sistema"]).read_text(encoding="utf-8").format(
    esquema_json=json.dumps(Salida.model_json_schema(), ensure_ascii=False)
)


def llamar_modelo(sistema: str, mensaje: str) -> tuple[str, dict]:
    cliente = genai.Client()  # toma GEMINI_API_KEY del entorno
    respuesta = cliente.models.generate_content(
        model=MODELO,
        contents=mensaje,
        config=types.GenerateContentConfig(
            system_instruction=sistema,               # el prompt de sistema va acá
            response_mime_type="application/json",   # pide JSON válido
        ),
    )
    uso = respuesta.usage_metadata
    tokens = {
        "tokens_entrada": uso.prompt_token_count,
        # si el modelo "piensa" antes de responder, esos tokens se cobran como salida
        "tokens_salida": (uso.candidates_token_count or 0) + (uso.thoughts_token_count or 0),
    }
    return respuesta.text, tokens



def motor(entrada: Entrada) -> dict:
    inicio = time.perf_counter()
    mensaje = entrada.model_dump_json()
    texto, uso = llamar_modelo(SISTEMA, mensaje)
    latencia_ms = (time.perf_counter() - inicio) * 1000
    costo = (uso["tokens_entrada"] / 1_000_000 * PRECIO_ENTRADA
             + uso["tokens_salida"] / 1_000_000 * PRECIO_SALIDA)

    # 5. MANEJO DE ERRORES: sumá acá el reintento y el error estructurado
    try:
        salida = Salida.model_validate_json(texto)
    except ValidationError as e:
        return {"error": [err["loc"] for err in e.errors()]}

    return {"salida": salida.model_dump(mode="json"), "tokens": uso,
            "costo_usd": costo, "latencia_ms": round(latencia_ms, 1)}

if __name__ == "__main__":

    texto_pieza = """FACTURA B N° 0003-00000158
Fecha: 05/12/2026
Plomería Rivas SRL - CUIT 30-71234567-1
1 x Mano de obra reparación de pérdida en cocina  $ 40.000,00
2 x Flexible de 40 cm  $ 3.500,00
TOTAL $ 47.000,00"""
    print(motor(Entrada(consorcio_id="CONS-0001", periodo_revision="12-2026", canal=Canal.whatsapp , texto_pieza=texto_pieza)))
