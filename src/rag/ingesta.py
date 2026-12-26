"""Ingesta, paso 1: leer los documentos del caso y separarlos en secciones."""
from enum import Enum
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field


class Rol(str, Enum):
    administracion = "administracion"
    consejo = "consejo"


class Documento(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    titulo: str = Field(min_length=5)
    consorcio_id: str = Field(pattern=r"^CONS-\d{4}$")
    roles: list[Rol] = Field(min_length=1)
    texto: str = Field(min_length=1)


def separar_encabezado(crudo: str) -> tuple[dict, str]:
    """Separa el encabezado (entre dos líneas ---) del cuerpo del documento."""
    partes = crudo.split("---\n", 2)
    if len(partes) != 3 or partes[0] != "":
        return {}, crudo  # no tiene encabezado
    datos = {}
    for linea in partes[1].splitlines():
        if ":" in linea:
            clave, valor = linea.split(":", 1)
            datos[clave.strip()] = valor.strip()
    return datos, partes[2]


def limpiar(texto: str) -> str:
    """Quita espacios repetidos y deja como máximo una línea en blanco seguida."""
    lineas = []
    for linea in texto.splitlines():
        linea = " ".join(linea.split())
        if linea == "" and (not lineas or lineas[-1] == ""):
            continue
        lineas.append(linea)
    return "\n".join(lineas).strip()


def leer_documento(ruta: Path) -> Documento:
    datos, cuerpo = separar_encabezado(ruta.read_text(encoding="utf-8"))
    # Regla segura: si el documento no dice quién puede leerlo, lo lee solo la Administración.
    roles = datos.get("roles") or "administracion"
    return Documento(
        id=ruta.stem,
        titulo=datos.get("titulo", ""),
        consorcio_id=datos.get("consorcio_id", ""),
        roles=[rol.strip() for rol in roles.split(",")],
        texto=limpiar(cuerpo),
    )


def leer_carpeta(carpeta: Path) -> list[Documento]:
    return [leer_documento(ruta) for ruta in sorted(carpeta.glob("*.md"))]


def dividir_secciones(texto: str) -> list[tuple[str, str]]:
    """Corta el texto en cada título "## ". Devuelve una lista de (sección, contenido)."""
    secciones = []
    for bloque in ("\n" + texto).split("\n## ")[1:]:  # [0] es lo anterior a la primera sección
        titulo, _, contenido = bloque.partition("\n")
        secciones.append((titulo.strip(), contenido.strip()))
    return secciones