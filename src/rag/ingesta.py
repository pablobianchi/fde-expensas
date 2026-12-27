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

# ---------- Paso 2: fragmentos (Recursive Character Chunking) ----------

# De mayor a menor: párrafo, línea, oración, palabra.
SEPARADORES = ["\n\n", "\n", ". ", " "]


class Fragmento(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    documento: str
    seccion: str
    consorcio_id: str
    roles: list[Rol] = Field(min_length=1)
    texto: str = Field(min_length=1)


def cortar(texto: str, tamano: int, separadores: list[str]) -> list[str]:
    """Corta con el primer separador; si una parte sigue siendo larga, prueba con el siguiente."""
    if len(texto) <= tamano:
        return [texto]
    if not separadores:  # no quedan separadores: corte fijo, como último recurso
        return [texto[i:i + tamano] for i in range(0, len(texto), tamano)]

    separador = separadores[0]
    partes = texto.split(separador)
    partes = [parte + separador for parte in partes[:-1]] + [partes[-1]]  # no perder el separador

    piezas = []
    actual = ""
    for parte in partes:
        if len(actual + parte) <= tamano:
            actual = actual + parte       # todavía entra: se suma
            continue
        if actual:
            piezas.append(actual)         # no entra: se cierra la pieza
        actual = ""
        if len(parte) <= tamano:
            actual = parte
        else:
            piezas.extend(cortar(parte, tamano, separadores[1:]))  # acá está lo recursivo
    if actual:
        piezas.append(actual)
    return piezas


def fragmentar(texto: str, tamano: int, solapamiento: int) -> list[str]:
    """Corta el texto y repite al inicio de cada pieza el final de la anterior."""
    piezas = [pieza.strip() for pieza in cortar(texto, tamano, SEPARADORES) if pieza.strip()]
    if solapamiento == 0:
        return piezas
    resultado = piezas[:1]
    for anterior, pieza in zip(piezas, piezas[1:]):
        cola = anterior[-solapamiento:]
        if len(anterior) > solapamiento and " " in cola:
            cola = cola.split(" ", 1)[1]  # descarta la palabra que quedó cortada
        resultado.append(cola + " " + pieza)
    return resultado


def armar_fragmentos(doc: Documento, tamano: int, solapamiento: int) -> list[Fragmento]:
    """Pasa un documento a fragmentos. Cada uno hereda el consorcio y los roles del documento."""
    fragmentos = []
    for seccion, contenido in dividir_secciones(doc.texto):
        for pieza in fragmentar(contenido, tamano, solapamiento):
            fragmentos.append(Fragmento(
                id=f"{doc.id}#{len(fragmentos)}",
                documento=doc.id,
                seccion=seccion,
                consorcio_id=doc.consorcio_id,
                roles=doc.roles,
                texto=f"{doc.titulo} · {seccion}\n{pieza}",  # contexto adelante (Contextual Retrieval)
            ))
    return fragmentos