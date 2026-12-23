"""Demo del reintento sin gastar tokens: reemplaza la llamada al modelo por respuestas armadas."""
import json

import motor
from contratos import Canal, Entrada

BUENA = {
    "cabecera": {"fecha": "05/12/2026", "cuit": "30712345671", "tipo": "factura_b",
                 "numero": "0003-00000158", "importe_total": 47000, "proveedor": "Plomería Rivas SRL"},
    "items": [{"cantidad": 1, "descripcion": "Mano de obra reparación de pérdida", "costo_unitario": 40000},
              {"cantidad": 2, "descripcion": "Flexible de 40 cm", "costo_unitario": 3500}],
    "categoria": "servicio", "observaciones": [],
    "motivo": "Arreglo puntual de plomería.", "requiere_humano": False, "confianza": 0.9,
}
MALA = dict(BUENA, confianza=1.5)   # rompe la regla de confianza: tiene que estar entre 0 y 1


def modelo_falso(respuestas: list[dict]):
    """Devuelve una función que responde, en orden, las respuestas armadas."""
    pendientes = list(respuestas)

    def llamar(sistema: str, mensaje: str) -> tuple[str, dict]:
        return json.dumps(pendientes.pop(0)), {"tokens_entrada": 1800, "tokens_salida": 250}

    return llamar


entrada = Entrada(consorcio_id="CONS-0001", periodo_revision="12-2026",
                  canal=Canal.mail, texto_pieza="(demo: el texto no se usa)")

print("== Caso A: falla, reintenta y corrige ==")
motor.llamar_modelo = modelo_falso([MALA, BUENA])
print(json.dumps(motor.motor(entrada), indent=2, ensure_ascii=False))

print("== Caso B: falla dos veces → error estructurado ==")
motor.llamar_modelo = modelo_falso([MALA, MALA])
print(json.dumps(motor.motor(entrada), indent=2, ensure_ascii=False))