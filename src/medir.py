"""Corre las 5 consultas de prueba, arma la tabla de medición y la guarda en resultados/medicion.md.

Fuente: Clase 2, diapositiva 51 ("src/medir.py corre tus 5 consultas y arma la tabla del PDF").
Se corre con: uv run python src/medir.py
"""
from datetime import datetime

from motor import CONFIG, MODELO, RAIZ, motor

CARPETA_CONSULTAS = RAIZ / "consultas"
ARCHIVO_RESULTADO = RAIZ / "resultados" / "medicion.md"
META_DETECCION = CONFIG["kpi"]["meta_deteccion"]

# Cada consulta: (archivo, tipo, canal, ¿debería pasar a revisión humana?)
# El último dato es lo que esperamos según la definición funcional (D14): sirve para medir la detección.
CONSULTAS = [
    ("1_tipica_plomero.txt", "Típica: plomero", "mail", False),
    ("2_tipica_abono_ascensores.txt", "Típica: abono de ascensores", "mail", False),
    ("3_limite_abono_duplicado.txt", "Límite: abono duplicado (H2)", "whatsapp", True),
    ("4_confusa_ferreteria.txt", "Confusa: ticket de ferretería", "otro", True),
    ("5_fuera_de_tema_vecino.txt", "Fuera de tema: reclamo de un vecino", "whatsapp", True),
]


def correr_consulta(archivo: str, canal: str) -> dict:
    """Lee la pieza del .txt, arma los datos de Entrada y llama al motor."""
    texto = (CARPETA_CONSULTAS / archivo).read_text(encoding="utf-8")
    datos = {
        "consorcio_id": "CONS-0001",
        "periodo_revision": "11-2026",
        "canal": canal,
        "texto_pieza": texto,
    }
    return motor(datos)


def si_no(valor) -> str:
    """True → Sí, False → No, None → — (cuando no hubo salida válida)."""
    if valor is None:
        return "—"
    return "Sí" if valor else "No"


# 1. Correr las 5 consultas y guardar lo que importa de cada una.
filas = []
for numero, (archivo, tipo, canal, esperado_humano) in enumerate(CONSULTAS, start=1):
    print(f"Consulta {numero}: {tipo}...")
    resultado = correr_consulta(archivo, canal)

    if resultado["ok"]:
        salida = resultado["salida"]
        categoria = salida["categoria"]
        observaciones = ", ".join(salida["observaciones"]) or "ninguna"
        obtenido_humano = salida["requiere_humano"]
        confianza = salida["confianza"]
    else:
        categoria = "—"
        observaciones = "error: " + resultado["etapa"]
        obtenido_humano = None
        confianza = None

    filas.append({
        "numero": numero,
        "tipo": tipo,
        "valido": resultado["ok"],
        "intentos": resultado["intentos"],
        "tokens_entrada": resultado["tokens_entrada"],
        "tokens_salida": resultado["tokens_salida"],
        "costo_usd": resultado["costo_usd"],
        "latencia_ms": resultado["latencia_ms"],
        "categoria": categoria,
        "observaciones": observaciones,
        "confianza": confianza,
        "esperado_humano": esperado_humano,
        "obtenido_humano": obtenido_humano,
    })

# 2. Promedios de las 5.
cantidad = len(filas)
prom_entrada = sum(f["tokens_entrada"] for f in filas) / cantidad
prom_salida = sum(f["tokens_salida"] for f in filas) / cantidad
prom_costo = sum(f["costo_usd"] for f in filas) / cantidad
prom_latencia = sum(f["latencia_ms"] for f in filas) / cantidad
validaron = sum(1 for f in filas if f["valido"])

# 3. Indicio del KPI técnico: de las consultas que DEBÍAN ir a revisión humana, cuántas fueron.
a_derivar = [f for f in filas if f["esperado_humano"]]
detectadas = [f for f in a_derivar if f["obtenido_humano"] is True]
tasa_deteccion = len(detectadas) / len(a_derivar)
cumple = "cumple" if tasa_deteccion >= META_DETECCION else "no cumple"

# 4. Armar la tabla en Markdown, lista para pegar en el PDF.
lineas = [
    "# Medición PE2 · Motor de revisión de gastos (Consortium)",
    "",
    f"Fecha: {datetime.now():%d/%m/%Y %H:%M} · Modelo: {MODELO} · "
    f"Tarifa paga: USD {CONFIG['proveedores'][CONFIG['proveedor']]['precio_entrada']} / "
    f"{CONFIG['proveedores'][CONFIG['proveedor']]['precio_salida']} por 1M de tokens (entrada / salida)",
    "",
    "| # | Consulta | ¿Validó? | Intentos | Tokens (entrada / salida) | Costo USD | Latencia ms "
    "| Categoría | Observaciones | Confianza | Revisión humana (esperada / obtenida) |",
    "|---|---|---|---|---|---|---|---|---|---|---|",
]
for f in filas:
    confianza = "—" if f["confianza"] is None else f"{f['confianza']:.2f}"
    lineas.append(
        f"| {f['numero']} | {f['tipo']} | {si_no(f['valido'])} | {f['intentos']} "
        f"| {f['tokens_entrada']} / {f['tokens_salida']} | {f['costo_usd']:.6f} | {f['latencia_ms']} "
        f"| {f['categoria']} | {f['observaciones']} | {confianza} "
        f"| {si_no(f['esperado_humano'])} / {si_no(f['obtenido_humano'])} |"
    )
lineas.append(
    f"| | **Promedio** | {validaron}/{cantidad} | | {prom_entrada:.0f} / {prom_salida:.0f} "
    f"| {prom_costo:.6f} | {prom_latencia:.0f} | | | | |"
)
lineas += [
    "",
    f"**KPI técnico (PE1): tasa de detección de observaciones.** Meta: ≥ {META_DETECCION:.0%}.",
    f"Medido: {len(detectadas)} de {len(a_derivar)} consultas que debían ir a revisión humana "
    f"= {tasa_deteccion:.0%} → {cumple} la meta.",
    "",
    "Con 5 consultas cada error pesa 20 puntos: es un indicio, no una medición del KPI "
    "(Clase 2). La meta se mide sobre el conjunto de prueba de 10 consorcios (PE1, PE6).",
]

ARCHIVO_RESULTADO.parent.mkdir(exist_ok=True)
ARCHIVO_RESULTADO.write_text("\n".join(lineas) + "\n", encoding="utf-8")
print("\n".join(lineas))
print(f"\nTabla guardada en {ARCHIVO_RESULTADO.relative_to(RAIZ)}")
