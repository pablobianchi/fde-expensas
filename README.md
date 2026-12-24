# fde-expensas · Motor LLM de revisión de gastos de consorcios

Pre-entrega 2 del curso Forward Deployed Engineer (CODER 105840). Caso: **Consortium**, una administración ficticia de 40 consorcios de CABA que revisa a mano las facturas de proveedores antes de enviarlas al estudio contable (ver la PE1).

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

uv run python src/motor.py           # una consulta real (factura de plomería)
uv run python src/demo_reintento.py  # salida inválida → reintento → error estructurado (sin gastar tokens)
uv run python src/medir.py           # las 5 consultas de prueba; guarda resultados/medicion.md
```

## Estructura

```
fde-expensas/
├── README.md
├── pyproject.toml / uv.lock / requirements.txt   dependencias
├── .env.example          nombre de la variable de la clave, sin valor (.env no se versiona)
├── config.toml           proveedor, modelo, precios, prompt, reintentos y meta del KPI
├── prompts/
│   └── sistema_v1.txt    prompt de sistema (plantilla con {esquema_json})
├── consultas/            las 5 piezas de prueba (.txt, datos ficticios)
├── resultados/
│   └── medicion.md       tabla de medición que genera medir.py
└── src/
    ├── contratos.py      contrato Pydantic: Entrada, Salida y sus reglas
    ├── motor.py          Entrada → Prompt → Modelo → Salida → Telemetría
    ├── reglas.py         reglas fijas de Python después de validar (ticket → revisión humana)
    ├── demo_reintento.py demo del reintento con respuestas armadas
    └── medir.py          corre las 5 consultas y arma la tabla con promedios
```

## Contrato de datos (`src/contratos.py`)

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
- La lectura de PDFs y el cruce con el borrador del estudio contable quedan para las próximas entregas.
