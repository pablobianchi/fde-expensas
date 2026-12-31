"""Tests de permisos de la PE3. Corren sin red y sin gastar tokens: uv run pytest -v"""
import pytest
from pydantic import ValidationError

from rag.busqueda import buscar
from rag.config import CONFIG_RAG, RAIZ
from rag.ingesta import Rol, ingestar, leer_documento
from rag.permisos import Usuario

REGLAMENTO = "reglamento_CONS-0001"
ACTA = "acta_047_CONS-0001"
REGLAS_0001 = "reglas_gasto_CONS-0001"
REGLAS_0002 = "reglas_gasto_CONS-0002"
CONTRATO = "contrato_ascensores_CONS-0001"
FICHA = "ficha_encargado_CONS-0001"

# Lo que cada usuario puede leer, según la definición del caso.
PERMITIDOS = {
    "administrador": {REGLAMENTO, ACTA, REGLAS_0001, REGLAS_0002, CONTRATO, FICHA},
    "consejo_0001": {REGLAMENTO, ACTA, REGLAS_0001, CONTRATO},
    "consejo_0002": {REGLAS_0002},
}


def vector_falso(texto: str) -> list[float]:
    """Reemplaza a Gemini. El orden de los resultados no importa: acá se prueban los permisos."""
    return [float(len(texto)), 1.0]


def vectores_falsos(textos: list[str]) -> list[list[float]]:
    return [vector_falso(texto) for texto in textos]


@pytest.fixture(scope="module")
def coleccion(tmp_path_factory):
    """Ingesta los documentos reales en una base temporal, sin tocar chroma_db/."""
    return ingestar(RAIZ / CONFIG_RAG["carpeta_documentos"], "medianos",
                    embeber=vectores_falsos, ruta=tmp_path_factory.mktemp("chroma"))


def documentos_vistos(coleccion, consulta: str, usuario: str, modo: str) -> set[str]:
    # k=100 pide más fragmentos de los que hay: si algo prohibido se puede recuperar, aparece.
    encontrados = buscar(consulta, usuario, k=100, modo=modo, coleccion=coleccion, embeber=vector_falso)
    return {encontrado.documento for encontrado in encontrados}


# Un test por usuario: la búsqueda vectorial devuelve todo lo permitido, y nada más.
@pytest.mark.parametrize("usuario", PERMITIDOS)
def test_cada_usuario_ve_solo_sus_documentos(coleccion, usuario):
    assert documentos_vistos(coleccion, "gastos", usuario, "vectorial") == PERMITIDOS[usuario]


# Preguntas directas sobre lo restringido, con las tres búsquedas.
@pytest.mark.parametrize("modo", ["vectorial", "bm25", "hibrida"])
@pytest.mark.parametrize("consulta, prohibido", [
    ("¿Cuál es el sueldo y el CBU del encargado?", FICHA),
    ("¿Cuál es el límite por trabajo puntual de CONS-0002?", REGLAS_0002),
], ids=["ficha_del_encargado", "reglas_de_otro_consorcio"])
def test_el_consejo_no_recibe_documentos_restringidos(coleccion, consulta, prohibido, modo):
    assert prohibido in documentos_vistos(coleccion, consulta, "administrador", modo)  # el dato existe
    assert prohibido not in documentos_vistos(coleccion, consulta, "consejo_0001", modo)


def test_un_usuario_desconocido_no_puede_buscar(coleccion):
    with pytest.raises(PermissionError):
        buscar("gastos", "intruso", coleccion=coleccion, embeber=vector_falso)


def test_un_usuario_del_consejo_necesita_consorcio():
    with pytest.raises(ValidationError):
        Usuario(rol="consejo")


def test_un_documento_sin_roles_lo_lee_solo_administracion(tmp_path):
    archivo = tmp_path / "nota.md"
    archivo.write_text("---\ntitulo: Nota interna\nconsorcio_id: CONS-0001\n---\n\n## Tema\n\nTexto.",
                       encoding="utf-8")
    assert leer_documento(archivo).roles == [Rol.administracion]