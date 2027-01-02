# fde-expensas · Asistente de revisión de gastos de consorcios

Pre-entregas 2 (motor LLM) y 3 (RAG con permisos) del curso Forward Deployed Engineer (CODER 105840). Caso: **Consortium**, una administración ficticia de 40 consorcios de CABA que revisa a mano las facturas de proveedores antes de enviarlas al estudio contable (ver la PE1).

El repositorio tiene dos partes:

- **Motor (PE2):** lee una factura y devuelve el gasto estructurado y validado.
- **RAG con permisos (PE3):** responde preguntas con los documentos del caso, cita sus fuentes y solo busca en lo que cada usuario puede leer.

El motor recibe **una pieza por vez** (el texto de una factura o comprobante), se la pasa a un modelo de lenguaje real y devuelve el gasto **estructurado y validado**: cabecera, ítems, categoría, observaciones y si requiere revisión humana, junto con los tokens, el costo en USD y la latencia de la llamada.

Historia de usuario de origen (PE1, HU1): *como Administrativo de Consortium, quiero que el asistente ordene cada gasto y marque los dudosos citando la regla, para revisar solo lo observado.*

## Requisitos

- [uv](https://docs.astral.sh/uv/) (instala Python 3.12 y las dependencias).
- Una clave de la API de Gemini (Google AI Studio). El plan gratuito alcanza.

## Cómo correrlo desde un clon limpio

```bash
git clone https://github.com/pablobianchi/fde-expensas.git
cd fde-expensas
uv sync                          # instala todo desde uv.lock
cp .env.example .env             # Windows: copy .env.example .env
# editá .env y completá GEMINI_API_KEY=<tu clave>

# PE2 · Motor
uv run python src/motor.py           # una consulta real (factura de plomería)
uv run python src/demo_reintento.py  # salida inválida → reintento → error estructurado (sin gastar tokens)
uv run python src/medir.py           # las 5 consultas de prueba; guarda resultados/medicion.md

# PE3 · RAG con permisos
uv run python src/ingestar.py        # primero: lee documentos/ y crea chroma_db/ (no se versiona)
uv run python src/preguntar.py "¿Qué dice el artículo 7?" consejo_0001   # respuesta con fuentes
uv run python src/comparar.py "¿Qué dice el artículo 7?" administrador   # vectorial, BM25 e híbrida
uv run python src/casos_hibrida.py   # 14 consultas: en qué lugar queda el fragmento correcto
uv run python src/evaluar_rag.py --responder   # las 10 preguntas; guarda resultados/evaluacion_rag.md
uv run pytest -v                     # tests de permisos y respuestas, sin red ni tokens
```

## Estructura

```
fde-expensas/
├── README.md
├── pyproject.toml / uv.lock / requirements.txt   dependencias
├── .env.example          nombre de la variable de la clave, sin valor (.env no se versiona)
├── config.toml           proveedor, modelo, precios, prompt, reintentos, meta del KPI y [rag]
├── prompts/
│   ├── sistema_v1.txt    prompt de sistema del motor (plantilla con {esquema_json})
│   └── rag_v1.txt        prompt de sistema del RAG
├── consultas/            las 5 piezas de prueba (.txt, datos ficticios)
├── documentos/           6 documentos ficticios (.md) con sus permisos en el encabezado
├── evaluacion/
│   └── preguntas.json    10 preguntas: 6 normales, 2 sin respuesta y 2 restringidas
├── resultados/
│   ├── medicion.md       tabla de medición que genera medir.py
│   └── evaluacion_rag.md medición Top-k que genera evaluar_rag.py
├── tests/                test_permisos.py y test_respuestas.py
└── src/
    ├── contratos.py      contrato Pydantic: Entrada, Salida y sus reglas
    ├── motor.py          Entrada → Prompt → Modelo → Salida → Telemetría
    ├── reglas.py         reglas fijas de Python después de validar (ticket → revisión humana)
    ├── demo_reintento.py demo del reintento con respuestas armadas
    ├── medir.py          corre las 5 consultas y arma la tabla con promedios
    ├── ingestar.py · preguntar.py · comparar.py · casos_hibrida.py · evaluar_rag.py   comandos de la PE3
    └── rag/
        ├── config.py     lee la sección [rag] de config.toml
        ├── ingesta.py    lectura, limpieza, fragmentado y guardado en ChromaDB
        ├── embeddings.py vectores con gemini-embedding-2
        ├── permisos.py   de un usuario al filtro de la consulta
        ├── busqueda.py   buscar(): vectorial + BM25, fusionadas con RRF
        └── respuesta.py  responder(): respuesta con fuentes o requiere_humano
```

## RAG con permisos (PE3)

**Ingesta.** Cada documento se corta por sección y después de forma recursiva. Cada fragmento lleva adelante el título y la sección, y guarda como metadatos `documento`, `seccion`, `consorcio_id`, `rol_administracion`, `rol_consejo` y `hash`. Un documento sin roles lo lee solo Administración.

**Permisos antes de buscar.** El filtro va en el `where` de la consulta a ChromaDB, y BM25 se arma solo con los fragmentos permitidos.

| Usuario de prueba | Qué puede leer |
|---|---|
| `administrador` | Todos los documentos |
| `consejo_0001` | Reglamento, acta 47, reglas de gasto y contrato de ascensores de CONS-0001. No ve la ficha del encargado ni CONS-0002 |
| `consejo_0002` | Las reglas de gasto de CONS-0002 |

Los usuarios están en `config.toml`. No hay inicio de sesión: el usuario se pasa como parámetro.

**Respuesta.** El modelo responde solo con los fragmentos recuperados. Python verifica las citas: sin una fuente que haya sido recuperada, devuelve `requiere_humano = true`. `responder()` usa una entrada propia (`usuario`, `consulta`, `k`), porque la `Entrada` del motor describe una factura.

**Medición.** Se comparan dos fragmentados, 250/0 y 600/60 (caracteres / solapamiento), con k = 4. Los dos traen el documento correcto en 8 de 8 preguntas; con la búsqueda híbrida, 600/60 trae los datos completos en 7 de 8 y 250/0 en 6 de 8. Se usa 600/60. Detalle en [`resultados/evaluacion_rag.md`](resultados/evaluacion_rag.md).

## Contrato de datos del motor (`src/contratos.py`)

**Entrada:** `consorcio_id` (`CONS-0001`), `periodo_revision` (`MM-AAAA`), `canal` (`mail` / `whatsapp` / `otro`) y `texto_pieza`.

**Salida:** `cabecera` (fecha `DD/MM/AAAA`, CUIT, tipo, número, importe total, proveedor, período), `items` (cantidad, descripción, costo unitario), `categoria` (`servicio` / `producto` / `abono` / `otra`), `observaciones`, `motivo`, `requiere_humano` y `confianza` (0 a 1).

Reglas de validación principales:

- Valores permitidos con `Enum` (canal, tipo de comprobante, categoría, observaciones) y `extra="forbid"`: el modelo no puede agregar campos.
- Formatos con patrón: `CONS-XXXX`, `MM-AAAA`, número `0001-00000123`, CUIT de 11 dígitos.
- CUIT con **dígito verificador** válido (módulo 11).
- La **suma de los ítems** (cantidad × costo unitario) tiene que coincidir con el importe total.
- Completitud: una factura necesita cabecera e ítems; si falta la fecha o el CUIT (o es un abono sin período), tiene que venir marcada `datos_incompletos`.
- Revisión humana: si hay observaciones, la categoría es `otra` o la confianza es menor a 0,6, `requiere_humano` tiene que ser `true`.

## Qué pasa cuando algo falla

El motor nunca devuelve un traceback: siempre responde un diccionario con `ok`, `etapa`, `salida` o `errores` (campo + problema), `intentos`, tokens, costo y latencia.

| Etapa | Cuándo | Qué hace |
|---|---|---|
| `VALIDACION_ENTRADA` | La Entrada no cumple el contrato | Corta antes de llamar al modelo (costo 0) |
| `CONFIGURACION` | Falta la clave o es inválida (400/401/403) | No reintenta: revisá `.env` |
| `VALIDACION_SALIDA` | La respuesta no valida dos veces | Registra el campo que falló, reintenta **una vez** mostrándole al modelo su respuesta y los errores, y si vuelve a fallar devuelve el error estructurado |
| `API_LIMITE` | 429, límite de uso | El SDK reintenta con espera; si sigue, error |
| `API_CONEXION` | 503 / 5xx, sin conexión o timeout | El SDK reintenta con espera (`reintentos_red`); si sigue, error |

## Medición

`uv run python src/medir.py` corre 5 consultas (2 típicas, 1 caso límite, 1 confusa y 1 fuera de tema) y guarda la tabla con tokens (del campo `usage`), costo en USD con la tarifa paga publicada y latencia en ms, con promedios y la comparación contra la meta del KPI técnico de la PE1 (detección ≥ 95%). Resultado en [`resultados/medicion.md`](resultados/medicion.md).

## Limitaciones conocidas (próximas entregas)

- Los duplicados (misma factura o abono repetido en el período) se detectan con reglas de Python contra un maestro de facturas: diseñado, todavía no implementado.
- El límite de gasto por consorcio y el control de encargado (`consorcios.json`) también están pendientes.
- La medición del RAG usa 10 preguntas: alcanza para comparar configuraciones, no para asegurar la calidad en producción.
- En la pregunta 9, hecha por el administrador, la búsqueda híbrida deja el fragmento con el sueldo fuera de los primeros 4; la vectorial sola lo trae.
- El costo que informa `responder()` no incluye el embedding de la consulta.
- La lectura de PDFs y el cruce con el borrador del estudio contable quedan para las próximas entregas.
