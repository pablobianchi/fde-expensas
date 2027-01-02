"""Responde preguntas con los documentos del caso, citando las fuentes o derivando a una persona."""
import json
import os
import time

import httpx
from google.genai import errors as errores_api
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from motor import (CARPETA_PROMPTS, DATOS_PROVEEDOR, MAX_INTENTOS, armar_resultado,
                   describir_errores, etapa_error_api, llamar_modelo)
from rag.busqueda import Encontrado, buscar
from rag.config import CONFIG_RAG
from rag.embeddings import embeber_consulta

SIN_EVIDENCIA = "No encontré información suficiente en los documentos que podés consultar."


class EntradaRag(BaseModel):
    model_config = ConfigDict(extra="forbid")

    usuario: str = Field(min_length=1)
    consulta: str = Field(min_length=3, max_length=1000)
    k: int = Field(default=CONFIG_RAG["busqueda"]["k"], ge=1, le=20)


class RespuestaModelo(BaseModel):
    """Lo que tiene que devolver el modelo."""
    model_config = ConfigDict(extra="forbid")

    respuesta: str
    fragmentos_usados: list[str]
    requiere_humano: bool
    motivo: str = Field(min_length=10)


class Fuente(BaseModel):
    documento: str
    seccion: str
    fragmento_id: str


class SalidaRag(BaseModel):
    """Lo que recibe el usuario."""
    respuesta: str
    fuentes: list[Fuente]
    requiere_humano: bool
    motivo: str


SISTEMA_RAG = (CARPETA_PROMPTS / CONFIG_RAG["respuesta"]["prompt"]).read_text(encoding="utf-8").format(
    esquema_json=json.dumps(RespuestaModelo.model_json_schema(), ensure_ascii=False)
)


def armar_mensaje(consulta: str, encontrados: list[Encontrado]) -> str:
    """El contexto se arma solo con lo que devolvió buscar(), que ya viene filtrado por permisos."""
    fragmentos = "\n".join(
        f'<fragmento id="{encontrado.fragmento_id}">\n{encontrado.texto}\n</fragmento>'
        for encontrado in encontrados
    )
    return f"<contexto>\n{fragmentos}\n</contexto>\n\n<pregunta>{consulta}</pregunta>"


def derivar(motivo: str) -> SalidaRag:
    return SalidaRag(respuesta=SIN_EVIDENCIA, fuentes=[], requiere_humano=True, motivo=motivo)


def controlar_fuentes(modelo: RespuestaModelo, encontrados: list[Encontrado]) -> SalidaRag:
    """Python verifica las citas: sin una fuente real, la respuesta no sale."""
    if modelo.requiere_humano:
        return derivar(modelo.motivo)
    recuperados = {encontrado.fragmento_id: encontrado for encontrado in encontrados}
    inventadas = [id_ for id_ in modelo.fragmentos_usados if id_ not in recuperados]
    if inventadas or not modelo.fragmentos_usados:
        return derivar("La respuesta del modelo no citó fuentes verificables.")
    fuentes = [
        Fuente(documento=recuperados[id_].documento, seccion=recuperados[id_].seccion, fragmento_id=id_)
        for id_ in dict.fromkeys(modelo.fragmentos_usados)  # sin repetidos y en el mismo orden
    ]
    return SalidaRag(respuesta=modelo.respuesta, fuentes=fuentes, requiere_humano=False, motivo=modelo.motivo)


def responder(datos: dict | EntradaRag, coleccion=None, embeber=embeber_consulta, llamar=llamar_modelo) -> dict:
    """Entrada → permisos y búsqueda → prompt → modelo → control de fuentes. Misma forma que motor()."""
    inicio = time.perf_counter()
    tokens = {"tokens_entrada": 0, "tokens_salida": 0}

    def fallar(etapa: str, intentos: int, errores: list[dict]) -> dict:
        salida = derivar("No se pudo completar la consulta por un error técnico o de acceso.")
        return armar_resultado(False, etapa, intentos, tokens, inicio, salida=salida.model_dump(), errores=errores)

    try:
        entrada = EntradaRag.model_validate(datos)
    except ValidationError as error:
        return fallar("VALIDACION_ENTRADA", 0, describir_errores(error))

    variable = DATOS_PROVEEDOR["variable_clave"]
    if llamar is llamar_modelo and not os.getenv(variable):
        return fallar("CONFIGURACION", 0, [{"campo": variable, "problema": "falta la clave en .env"}])

    intento = 0
    try:
        encontrados = buscar(entrada.consulta, entrada.usuario, entrada.k, coleccion=coleccion, embeber=embeber)
        if not encontrados:
            salida = derivar("No hay documentos que el usuario pueda consultar.")
            return armar_resultado(True, "OK", 0, tokens, inicio, salida=salida.model_dump())

        mensaje_original = armar_mensaje(entrada.consulta, encontrados)
        mensaje = mensaje_original
        for intento in range(1, MAX_INTENTOS + 1):
            texto, uso = llamar(SISTEMA_RAG, mensaje)
            tokens["tokens_entrada"] += uso["tokens_entrada"]
            tokens["tokens_salida"] += uso["tokens_salida"]
            try:
                modelo = RespuestaModelo.model_validate_json(texto)
            except ValidationError as error:
                errores = describir_errores(error)
                mensaje = (mensaje_original + "\n\nTu respuesta anterior no cumplió el esquema:\n"
                           + json.dumps(errores, ensure_ascii=False) + "\nRespondé de nuevo con el JSON corregido.")
                continue
            salida = controlar_fuentes(modelo, encontrados)
            return armar_resultado(True, "OK", intento, tokens, inicio, salida=salida.model_dump())
        return fallar("VALIDACION_SALIDA", MAX_INTENTOS, errores)
    except PermissionError as error:
        return fallar("PERMISOS", intento, [{"campo": "usuario", "problema": str(error)}])
    except errores_api.APIError as error:
        return fallar(etapa_error_api(error), intento, [{"campo": "api", "problema": f"{error.code} {error.status}"}])
    except httpx.HTTPError as error:  # sin conexión o timeout
        return fallar("API_CONEXION", intento, [{"campo": "api", "problema": type(error).__name__}])