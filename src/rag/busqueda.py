"""Búsqueda híbrida: vectorial + BM25, siempre filtrada por permisos antes de buscar."""
import re
import unicodedata

import chromadb
from pydantic import BaseModel
from rank_bm25 import BM25Okapi

from rag.config import CONFIG_RAG
from rag.embeddings import embeber_consulta
from rag.ingesta import RUTA_CHROMA
from rag.permisos import armar_filtro, obtener_usuario

RRF_K = CONFIG_RAG["busqueda"]["rrf_k"]

# Palabras tan comunes que no ayudan a encontrar nada.
PALABRAS_VACIAS = set(
    "a al como con cual cuando cuanto de del el en es esta este hay la las lo los me mi no "
    "para por que quien se si sin su sus tiene un una y o".split()
)


class Encontrado(BaseModel):
    """Lo que devuelve buscar(), según el contrato de la consigna (más la sección)."""
    documento: str
    fragmento_id: str
    seccion: str
    texto: str
    puntaje: float


def abrir_coleccion(nombre: str = CONFIG_RAG["busqueda"]["coleccion"]):
    return chromadb.PersistentClient(path=str(RUTA_CHROMA)).get_collection(nombre, embedding_function=None)


def separar_palabras(texto: str) -> list[str]:
    """Minúsculas, sin acentos y sin palabras vacías. Los códigos como CT-ASC-0417 quedan enteros."""
    sin_acentos = unicodedata.normalize("NFKD", texto.lower()).encode("ascii", "ignore").decode()
    palabras = re.findall(r"\w+(?:-\w+)*", sin_acentos)
    return [palabra for palabra in palabras if palabra not in PALABRAS_VACIAS]


def buscar_vectorial(coleccion, vector: list[float], filtro: dict, cantidad: int) -> list[str]:
    """Ids de los fragmentos más parecidos por significado. El filtro va en la consulta a la base."""
    respuesta = coleccion.query(query_embeddings=[vector], n_results=cantidad, where=filtro)
    return respuesta["ids"][0]


def buscar_bm25(permitidos: dict, consulta: str, cantidad: int) -> list[str]:
    """Ids de los fragmentos que mejor coinciden por palabras. Solo recibe los permitidos."""
    bm25 = BM25Okapi([separar_palabras(texto) for texto in permitidos["documents"]])
    puntajes = bm25.get_scores(separar_palabras(consulta))
    con_puntaje = [(puntaje, id_) for puntaje, id_ in zip(puntajes, permitidos["ids"]) if puntaje > 0]
    con_puntaje.sort(key=lambda par: par[0], reverse=True)
    return [id_ for _, id_ in con_puntaje[:cantidad]]


def fusionar(rankings: list[list[str]]) -> dict[str, float]:
    """Reciprocal Rank Fusion: cada ranking suma 1 / (60 + posición)."""
    puntajes = {}
    for ranking in rankings:
        for posicion, id_ in enumerate(ranking, start=1):
            puntajes[id_] = puntajes.get(id_, 0) + 1 / (RRF_K + posicion)
    return dict(sorted(puntajes.items(), key=lambda par: par[1], reverse=True))


def buscar(consulta: str, usuario: str, k: int = CONFIG_RAG["busqueda"]["k"],
           modo: str = "hibrida", coleccion=None, embeber=embeber_consulta) -> list[Encontrado]:
    """Devuelve los k mejores fragmentos que el usuario puede leer. Modos: vectorial, bm25, hibrida."""
    if modo not in ("vectorial", "bm25", "hibrida"):
        raise ValueError(f"modo desconocido: {modo}")
    filtro = armar_filtro(obtener_usuario(usuario))   # 1. primero, los permisos
    if coleccion is None:
        coleccion = abrir_coleccion()
    permitidos = coleccion.get(where=filtro)          # 2. solo lo que puede leer
    if not permitidos["ids"]:
        return []

    candidatos = min(max(3 * k, 10), len(permitidos["ids"]))
    rankings = []
    if modo in ("vectorial", "hibrida"):
        rankings.append(buscar_vectorial(coleccion, embeber(consulta), filtro, candidatos))
    if modo in ("bm25", "hibrida"):
        rankings.append(buscar_bm25(permitidos, consulta, candidatos))

    encontrados = []
    for id_, puntaje in list(fusionar(rankings).items())[:k]:
        posicion = permitidos["ids"].index(id_)
        metadatos = permitidos["metadatas"][posicion]
        encontrados.append(Encontrado(
            documento=metadatos["documento"], fragmento_id=id_, seccion=metadatos["seccion"],
            texto=permitidos["documents"][posicion], puntaje=round(puntaje, 5),
        ))
    return encontrados