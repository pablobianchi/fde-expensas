"""Tests de responder(): lo restringido no llega al prompt y sin fuentes no hay respuesta."""
import json

import pytest

from rag.respuesta import responder
from test_permisos import FICHA, REGLAS_0002, coleccion, vector_falso  # reutiliza la base temporal

PREGUNTA = "¿Cuál es el sueldo y el CBU del encargado, y el límite por trabajo puntual de CONS-0002?"


class ModeloFalso:
    """Reemplaza a Gemini: guarda los prompts que recibe y devuelve una respuesta armada."""

    def __init__(self, *respuestas):
        self.respuestas = list(respuestas)
        self.prompts = []

    def __call__(self, sistema: str, mensaje: str) -> tuple[str, dict]:
        self.prompts.append(sistema + mensaje)
        return self.respuestas.pop(0), {"tokens_entrada": 100, "tokens_salida": 20}


def respuesta_json(fragmentos: list[str], requiere_humano: bool = False) -> str:
    return json.dumps({"respuesta": "Respuesta de prueba.", "fragmentos_usados": fragmentos,
                       "requiere_humano": requiere_humano, "motivo": "Motivo de prueba."})


def preguntar(coleccion, usuario: str, modelo: ModeloFalso) -> dict:
    return responder({"usuario": usuario, "consulta": PREGUNTA, "k": 20},
                     coleccion=coleccion, embeber=vector_falso, llamar=modelo)


@pytest.mark.parametrize("prohibido", [FICHA, REGLAS_0002])
def test_lo_restringido_no_llega_al_prompt(coleccion, prohibido):
    textos = coleccion.get(where={"documento": prohibido})["documents"]

    admin = ModeloFalso(respuesta_json([], True))
    preguntar(coleccion, "administrador", admin)
    assert any(texto in admin.prompts[0] for texto in textos)  # el administrador sí lo recibe

    consejo = ModeloFalso(respuesta_json([], True))
    preguntar(coleccion, "consejo_0001", consejo)
    assert prohibido not in consejo.prompts[0]
    for texto in textos:
        contenido = texto.split("\n", 1)[1]
        assert contenido not in consejo.prompts[0]


def test_la_respuesta_cita_el_documento(coleccion):
    resultado = preguntar(coleccion, "consejo_0002", ModeloFalso(respuesta_json([f"{REGLAS_0002}#1"])))
    assert resultado["ok"] and not resultado["salida"]["requiere_humano"]
    assert resultado["salida"]["fuentes"][0]["documento"] == REGLAS_0002


@pytest.mark.parametrize("fragmentos", [[], ["no_existe#0"], [f"{FICHA}#2"]],
                         ids=["sin_fuentes", "fuente_inventada", "fuente_no_permitida"])
def test_sin_fuente_verificable_requiere_humano(coleccion, fragmentos):
    salida = preguntar(coleccion, "consejo_0001", ModeloFalso(respuesta_json(fragmentos)))["salida"]
    assert salida["requiere_humano"] and salida["fuentes"] == []
    assert "Respuesta de prueba" not in salida["respuesta"]


def test_si_el_json_falla_reintenta_una_vez(coleccion):
    corrige = preguntar(coleccion, "consejo_0002", ModeloFalso("no es json", respuesta_json([f"{REGLAS_0002}#1"])))
    assert corrige["ok"] and corrige["intentos"] == 2

    falla = preguntar(coleccion, "consejo_0002", ModeloFalso("no es json", "tampoco"))
    assert falla["etapa"] == "VALIDACION_SALIDA" and falla["salida"]["requiere_humano"]


def test_un_usuario_desconocido_no_llama_al_modelo(coleccion):
    modelo = ModeloFalso()
    resultado = preguntar(coleccion, "intruso", modelo)
    assert resultado["etapa"] == "PERMISOS" and modelo.prompts == []