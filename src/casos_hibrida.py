"""Busca consultas donde la híbrida acierta y la vectorial sola falla (consigna de la PE3).

Se corre con: uv run python src/casos_hibrida.py
"""
from rag.busqueda import abrir_coleccion, buscar
from rag.embeddings import pedir_vectores

# Cada caso: (consulta, fragmento correcto en la colección "medianos").
CASOS = [
    ("¿Cuál es el límite por trabajo puntual de CONS-0002?", "reglas_gasto_CONS-0002#1"),
    ("¿Cuál es el sueldo del encargado?", "ficha_encargado_CONS-0001#2"),
    ("¿Qué se aprobó en el acta N° 12?", "reglas_gasto_CONS-0002#0"),
    ("¿Qué versión reemplazó a RG-0001-02?", "reglas_gasto_CONS-0001#0"),
    ("¿Qué gastos no paga la UF 02?", "reglamento_CONS-0001#3"),
    ("¿Qué cargo tiene la UF 18?", "acta_047_CONS-0001#5"),
    ("¿Qué dice el artículo 7?", "reglamento_CONS-0001#6"),
    ("¿Qué dice la cláusula 7?", "contrato_ascensores_CONS-0001#6"),
    ("¿Qué dice la regla 5 de CONS-0002?", "reglas_gasto_CONS-0002#4"),
    ("¿Qué abonos tiene CONS-0002?", "reglas_gasto_CONS-0002#3"),
    ("¿Cómo es la caja chica de CONS-0002?", "reglas_gasto_CONS-0002#4"),
    ("¿Qué autorización vence el 31/12/2026?", "acta_047_CONS-0001#3"),
    ("¿Qué trabajo se aprobó por $ 480.000,00?", "acta_047_CONS-0001#3"),
    ("¿Para qué se pueden gastar $ 400.000,00?", "reglas_gasto_CONS-0001#3"),
]


def posicion(encontrados: list, correcto: str) -> int | None:
    """Lugar en que apareció el fragmento correcto (1 = primero). None si no apareció."""
    for lugar, encontrado in enumerate(encontrados, start=1):
        if encontrado.fragmento_id == correcto:
            return lugar
    return None


coleccion = abrir_coleccion("medianos")
# Una sola llamada a Gemini para todas las consultas, con el mismo formato que embeber_consulta.
vectores = pedir_vectores([f"task: question answering | query: {consulta}" for consulta, _ in CASOS])

print("Lugar del fragmento correcto (1 = primero)\n")
print("| Consulta | Vectorial | BM25 | Híbrida | ¿Sirve? |")
print("|---|---|---|---|---|")
primeros = {"vectorial": 0, "bm25": 0, "hibrida": 0}
for (consulta, correcto), vector in zip(CASOS, vectores):
    lugares = {}
    for modo in primeros:
        encontrados = buscar(consulta, "administrador", k=10, modo=modo, coleccion=coleccion,
                             embeber=lambda _, v=vector: v)
        lugares[modo] = posicion(encontrados, correcto)
        if lugares[modo] == 1:
            primeros[modo] = primeros[modo] + 1
    sirve = "SÍ" if lugares["hibrida"] == 1 and lugares["vectorial"] != 1 else ""
    print(f"| {consulta} | {lugares['vectorial'] or '—'} | {lugares['bm25'] or '—'} "
          f"| {lugares['hibrida'] or '—'} | {sirve} |")

print("\nVeces en primer lugar, sobre", len(CASOS), "consultas:", primeros)
