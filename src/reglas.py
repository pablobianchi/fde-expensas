"""Reglas fijas que aplica Python después de validar la salida del modelo (D2, D18)."""
from contratos import Observacion, Salida, Tipo


def aplicar_reglas(salida: Salida) -> Salida:
    # D18: un ticket no es una factura formal (caja chica): siempre lo revisa una persona.
    if salida.cabecera is not None and salida.cabecera.tipo == Tipo.ticket:
        if Observacion.es_ticket not in salida.observaciones:
            salida.observaciones.append(Observacion.es_ticket)
        salida.requiere_humano = True
    return salida