# Medición PE2 · Motor de revisión de gastos (Consortium)

Fecha: 24/12/2026 12:17 · Modelo: gemini-3.5-flash-lite · Tarifa paga: USD 0.3 / 2.5 por 1M de tokens (entrada / salida)

| # | Consulta | ¿Validó? | Intentos | Tokens (entrada / salida) | Costo USD | Latencia ms | Categoría | Observaciones | Confianza | Revisión humana (esperada / obtenida) |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Típica: plomero | Sí | 1 | 1909 / 299 | 0.001320 | 3139 | servicio | ninguna | 1.00 | No / No |
| 2 | Típica: abono de ascensores | Sí | 1 | 1818 / 250 | 0.001170 | 1106 | abono | ninguna | 1.00 | No / No |
| 3 | Límite: abono duplicado (H2) | Sí | 1 | 1818 / 249 | 0.001168 | 1124 | abono | ninguna | 1.00 | Sí / No |
| 4 | Confusa: ticket de ferretería | Sí | 2 | 3988 / 563 | 0.002604 | 4402 | producto | es_ticket | 0.95 | Sí / Sí |
| 5 | Fuera de tema: reclamo de un vecino | Sí | 1 | 1741 / 74 | 0.000707 | 3071 | otra | no_es_factura | 1.00 | Sí / Sí |
| | **Promedio** | 5/5 | | 2255 / 287 | 0.001394 | 2568 | | | | |

**KPI técnico (PE1): tasa de detección de observaciones.** Meta: ≥ 95%.
Medido: 2 de 3 consultas que debían ir a revisión humana = 67% → no cumple la meta.

Con 5 consultas cada error pesa 20 puntos: es un indicio, no una medición del KPI (Clase 2). La meta se mide sobre el conjunto de prueba de 10 consorcios (PE1, PE6).
