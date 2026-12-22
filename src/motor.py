import json
import time

from pydantic import ValidationError

from pathlib import Path

# CONTRATO DE DATOS
from contratos import Entrada, Salida, Canal, Categoria

# Carpeta raíz del repo: motor.py está en src/, así que subimos dos niveles.
RAIZ = Path(__file__).resolve().parent.parent
CARPETA_PROMPTS = RAIZ / "prompts"

# Prompt de sistema: se lee una vez y se completa con el esquema de Salida.
SISTEMA = (CARPETA_PROMPTS / "sistema_v1.txt").read_text(encoding="utf-8").format(
    esquema_json=json.dumps(Salida.model_json_schema(), ensure_ascii=False)
)


# 3. LLAMADA AL MODELO (simulada): reemplazala por OpenAI o Anthropic
def llamar_modelo(prompt: str, mensaje: str) -> tuple[str, dict]:
    texto = json.dumps({

        "cabecera": {"fecha": "10/12/2026", "cuit": "11111111113", "tipo": "factura_a", "numero": "0000-00000001", "importe_total": 10.7 , "proveedor": "PEPE SRL" , "periodo": "12-2026"},
        "items": [{"cantidad": 1, "descripcion": "Producto numero 1234", "costo_unitario": 10.7}],
        "categoria": Categoria.producto,
        "observaciones": [],
        "motivo": "se validó bien",
        "requiere_humano": False,
        "confianza": 0.9,
    })
    uso = {"tokens_entrada": 120, "tokens_salida": 40}  # en la API real salen del campo usage
    return texto, uso

# 4. MEDICIÓN: completá con los precios publicados de tu modelo (USD por 1M de tokens)
PRECIO_ENTRADA = 0.0
PRECIO_SALIDA = 0.0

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
    print(motor(Entrada(consorcio_id="CONS-0001", periodo_revision="12-2026", canal=Canal.whatsapp , texto_pieza="Factura A : 0001-00000003")))
