import json
import time
import logging
import os

from pydantic import ValidationError

from pathlib import Path

# CONTRATO DE DATOS
from contratos import Entrada, Salida, Canal
from reglas import aplicar_reglas

# LLM
from dotenv import load_dotenv
from google import genai
from google.genai import types
from google.genai import errors as errores_api

import tomllib

logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
log = logging.getLogger("motor")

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
MAX_INTENTOS = CONFIG["max_intentos"]

# Prompt de sistema: se lee una vez y se completa con el esquema de Salida.
SISTEMA = (CARPETA_PROMPTS / CONFIG["prompt_sistema"]).read_text(encoding="utf-8").format(
    esquema_json=json.dumps(Salida.model_json_schema(), ensure_ascii=False)
)

def llamar_modelo(sistema: str, mensaje: str) -> tuple[str, dict]:


     # El cliente se crea acá y no al importar: así, si falta la clave, motor() la detecta antes y devuelve CONFIGURACION.
    cliente = genai.Client(http_options=types.HttpOptions(
        retry_options=types.HttpRetryOptions(attempts=CONFIG["reintentos_red"], initial_delay=2.0)
    ))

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
    return respuesta.text or "", tokens


def describir_errores(error: ValidationError) -> list[dict]:
    """Convierte un ValidationError en una lista de {campo, problema}.
    No incluye el valor recibido (err["input"]): puede tener datos personales."""
    errores = []
    for err in error.errors():
        campo = ".".join(str(parte) for parte in err["loc"]) or "salida"
        errores.append({"campo": campo, "problema": err["msg"]})
    return errores


def armar_resultado(ok: bool, etapa: str, intentos: int, tokens: dict, inicio: float,
                    salida: dict | None = None, errores: list | None = None) -> dict:
    """Arma la respuesta del motor, con la misma forma si salió bien o mal."""
    costo = (tokens["tokens_entrada"] / 1_000_000 * PRECIO_ENTRADA
             + tokens["tokens_salida"] / 1_000_000 * PRECIO_SALIDA)
    resultado = {"ok": ok, "etapa": etapa}
    if salida is not None:
        resultado["salida"] = salida
    if errores:
        resultado["errores"] = errores
    resultado["intentos"] = intentos
    resultado["tokens_entrada"] = tokens["tokens_entrada"]
    resultado["tokens_salida"] = tokens["tokens_salida"]
    resultado["costo_usd"] = round(costo, 6)
    resultado["latencia_ms"] = round((time.perf_counter() - inicio) * 1000)
    resultado["modelo"] = MODELO
    return resultado


def etapa_error_api(error: errores_api.APIError) -> str:
    """Traduce el código HTTP del error de Gemini a una etapa del motor."""
    if error.code == 429:
        return "API_LIMITE"        # superaste el límite de uso
    if error.code in (400, 401, 403):
        return "CONFIGURACION"     # clave inválida o mal configurada: no tiene sentido reintentar
    return "API_CONEXION"          # 5xx: el servidor falló o está saturado (como el 503)

def motor(datos: dict | Entrada) -> dict:
    inicio = time.perf_counter()
    tokens = {"tokens_entrada": 0, "tokens_salida": 0}

    # Etapa 1: validar lo que entra, antes de gastar una llamada.
    try:
        entrada = Entrada.model_validate(datos)
    except ValidationError as error:
        return armar_resultado(False, "VALIDACION_ENTRADA", 0, tokens, inicio,
                               errores=describir_errores(error))

    if not os.getenv(DATOS_PROVEEDOR["variable_clave"]):
        return armar_resultado(False, "CONFIGURACION", 0, tokens, inicio, errores=[
            {"campo": DATOS_PROVEEDOR["variable_clave"], "problema": "falta la clave en .env"}])

    mensaje = entrada.model_dump_json()
    errores = []
    for intento in range(1, MAX_INTENTOS + 1):
        try:
            texto, uso = llamar_modelo(SISTEMA, mensaje)
        except errores_api.APIError as error:
            log.error("Intento %d: error de API %s", intento, error.code)
            return armar_resultado(False, etapa_error_api(error), intento, tokens, inicio, errores=[
                {"campo": "api", "problema": f"{error.code} {error.status}: {error.message}"}])
        except Exception as error:  # sin conexión, DNS, timeout: no llegó a responder
            log.error("Intento %d: falla de conexión %s", intento, type(error).__name__)
            return armar_resultado(False, "API_CONEXION", intento, tokens, inicio, errores=[
                {"campo": "api", "problema": f"{type(error).__name__}: {error}"}])

        tokens["tokens_entrada"] += uso["tokens_entrada"]   # el fallo también cuesta
        tokens["tokens_salida"] += uso["tokens_salida"]

        try:
            salida = Salida.model_validate_json(texto)
            salida = aplicar_reglas(salida)          # reglas fijas de Python
            return armar_resultado(True, "OK", intento, tokens, inicio,
                                   salida=salida.model_dump(mode="json"))
        except ValidationError as error:
            errores = describir_errores(error)
            log.warning("Intento %d: la salida no validó: %s", intento, errores)
            # Reintento útil: el modelo ve su respuesta y qué campo falló.
            mensaje = (entrada.model_dump_json()
                       + "\n\nTu respuesta anterior fue:\n" + texto
                       + "\n\nNo cumplió el esquema por estos errores:\n"
                       + json.dumps(errores, ensure_ascii=False)
                       + "\nRespondé de nuevo con el JSON corregido.")

    return armar_resultado(False, "VALIDACION_SALIDA", MAX_INTENTOS, tokens, inicio, errores=errores)

if __name__ == "__main__":

    texto_pieza = """FACTURA B N° 0003-00000158
Fecha: 05/12/2026
Plomería Rivas SRL - CUIT 30-71234567-1
1 x Mano de obra reparación de pérdida en cocina  $ 40.000,00
2 x Flexible de 40 cm  $ 3.500,00
TOTAL $ 47.000,00"""
    
    #sin validacion de entrada
    #print(motor(Entrada(consorcio_id="CONS-0001", periodo_revision="12-2026", canal=Canal.whatsapp , texto_pieza=texto_pieza)))
    
    #validando entrada
    print(motor({"consorcio_id": "CONS-0001", "periodo_revision": "12-2026",
                 "canal": "whatsapp", "texto_pieza": texto_pieza}))
    
    #validando entrada + error
    #print(motor({"consorcio_id": "CONS-7", "periodo_revision": "2026-12", "canal": "fax", "texto_pieza": ""}))