import json
import time

from pydantic import ValidationError


# 1. CONTRATO DE DATOS: cambiá estos campos por los de tu historia de usuario
from contratos import Entrada, Salida, Canal, Categoria

# 2. PROMPT COMO PLANTILLA SEPARADA
PROMPT = """Sos el asistente de atención al cliente de TiendaSur.
Respondé SOLO con un JSON con los campos: categoria, respuesta_sugerida, requiere_humano y confianza.
Consulta: {texto_pieza}
Consorcio: {consorcio_id}"""

# 3. LLAMADA AL MODELO (simulada): reemplazala por OpenAI o Anthropic
def llamar_modelo(prompt: str) -> tuple[str, dict]:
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
    texto, uso = llamar_modelo(PROMPT.format(**entrada.model_dump()))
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
