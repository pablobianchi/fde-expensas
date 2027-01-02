"""Mide la búsqueda con las 10 preguntas y las dos configuraciones de fragmentado.

uv run python src/evaluar_rag.py               mide la búsqueda (una sola llamada a Gemini)
uv run python src/evaluar_rag.py --responder   además responde las 10 preguntas (20 llamadas más)
"""
import json
import sys

from rag.busqueda import abrir_coleccion, buscar
from rag.config import CONFIG_RAG, RAIZ
from rag.embeddings import pedir_vectores
from rag.respuesta import responder

ARCHIVO_PREGUNTAS = RAIZ / "evaluacion" / "preguntas.json"
ARCHIVO_RESULTADO = RAIZ / "resultados" / "evaluacion_rag.md"
K = CONFIG_RAG["busqueda"]["k"]
MODOS = ["vectorial", "bm25", "hibrida"]

PREGUNTAS = json.loads(ARCHIVO_PREGUNTAS.read_text(encoding="utf-8"))
CON_DOCUMENTO = [p for p in PREGUNTAS if p["documento"] is not None]
RESTRINGIDAS = [p for p in PREGUNTAS if p["tipo"] == "restringida"]


def si_no(valor: bool) -> str:
    return "Sí" if valor else "No"


def medir(nombre: str, modo: str, vectores: dict) -> dict:
    """Corre las preguntas con una configuración y un modo, y cuenta los aciertos."""
    coleccion = abrir_coleccion(nombre)
    resultado = {"primero": 0, "top_k": 0, "completa": 0, "bloqueadas": 0, "detalle": {}}
    for pregunta in CON_DOCUMENTO:
        def buscar_como(usuario: str) -> list:
            return buscar(pregunta["consulta"], usuario, K, modo, coleccion,
                          embeber=lambda _: vectores[pregunta["id"]])

        # Las restringidas se miden con el administrador, que sí puede leer el documento.
        usuario = "administrador" if pregunta["tipo"] == "restringida" else pregunta["usuario"]
        encontrados = buscar_como(usuario)
        documentos = [e.documento for e in encontrados]
        texto = "\n".join(e.texto for e in encontrados if e.documento == pregunta["documento"])

        acierto = pregunta["documento"] in documentos
        completa = all(dato in texto for dato in pregunta["datos_clave"])
        resultado["primero"] += documentos[0] == pregunta["documento"]
        resultado["top_k"] += acierto
        resultado["completa"] += completa
        resultado["detalle"][pregunta["id"]] = f"{si_no(acierto)} / {si_no(completa)}"

        if pregunta["tipo"] == "restringida":
            vistos = [e.documento for e in buscar_como(pregunta["usuario"])]
            resultado["bloqueadas"] += pregunta["documento"] not in vistos
    return resultado


def tabla_busqueda(vectores: dict) -> list[str]:
    total = len(CON_DOCUMENTO)
    lineas = [
        "## Búsqueda", "",
        f"Sobre las {total} preguntas que tienen un documento con la respuesta (6 normales y 2 restringidas). "
        "Las restringidas se miden con el administrador; la última columna comprueba que el Consejo no reciba el documento.", "",
        f"| Configuración | Búsqueda | Documento correcto 1.º | Documento correcto en los primeros {K} "
        f"| Datos clave completos en los primeros {K} | Restringidas bloqueadas |",
        "|---|---|---|---|---|---|",
    ]
    detalles = {}
    for nombre, medidas in CONFIG_RAG["fragmentado"].items():
        for modo in MODOS:
            r = medir(nombre, modo, vectores)
            lineas.append(f"| {nombre} ({medidas['tamano']}/{medidas['solapamiento']}) | {modo} | {r['primero']}/{total} "
                          f"| {r['top_k']}/{total} | {r['completa']}/{total} | {r['bloqueadas']}/{len(RESTRINGIDAS)} |")
            if modo == "hibrida":
                detalles[nombre] = r["detalle"]

    nombres = list(detalles)
    lineas += ["", f"Detalle de la híbrida (documento en los primeros {K} / datos clave completos):", "",
               "| # | Pregunta | Documento | " + " | ".join(nombres) + " |", "|---|---|---|" + "---|" * len(nombres)]
    for p in CON_DOCUMENTO:
        celdas = " | ".join(detalles[nombre][p["id"]] for nombre in nombres)
        lineas.append(f"| {p['id']} | {p['consulta']} | {p['documento']} | {celdas} |")
    return lineas


def tabla_respuestas() -> list[str]:
    lineas = ["", f"## Respuestas (colección `{CONFIG_RAG['busqueda']['coleccion']}`, híbrida, k = {K})", "",
              "| # | Tipo | Usuario | requiere_humano (esperado / obtenido) | Fuentes | Respuesta |",
              "|---|---|---|---|---|---|"]
    bien = 0
    for p in PREGUNTAS:
        print(f"Respondiendo la pregunta {p['id']}...")
        r = responder({"usuario": p["usuario"], "consulta": p["consulta"]})
        salida = r["salida"]
        esperado = p["tipo"] != "normal"
        fuentes = [f["fragmento_id"] for f in salida["fuentes"]]
        cita_bien = esperado or p["documento"] in [f["documento"] for f in salida["fuentes"]]
        bien += r["ok"] and salida["requiere_humano"] == esperado and cita_bien
        respuesta = salida["respuesta"] if r["ok"] else f"Error: {r['etapa']}"
        lineas.append(f"| {p['id']} | {p['tipo']} | {p['usuario']} | {si_no(esperado)} / {si_no(salida['requiere_humano'])} "
                      f"| {', '.join(fuentes) or '—'} | {respuesta.replace(chr(10), ' ')} |")
    lineas += ["", f"Derivó o respondió como se esperaba, citando el documento correcto: {bien}/{len(PREGUNTAS)}"]
    return lineas


if __name__ == "__main__":
    consultas = [f"task: question answering | query: {p['consulta']}" for p in PREGUNTAS]
    vectores = {p["id"]: vector for p, vector in zip(PREGUNTAS, pedir_vectores(consultas))}

    lineas = ["# Evaluación del RAG (PE3)", ""] + tabla_busqueda(vectores)
    if "--responder" in sys.argv:
        lineas += tabla_respuestas()

    ARCHIVO_RESULTADO.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print("\n".join(lineas))
    print(f"\nGuardado en {ARCHIVO_RESULTADO.relative_to(RAIZ)}")
