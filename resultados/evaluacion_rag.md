# Evaluación del RAG (PE3)

## Búsqueda

Sobre las 8 preguntas que tienen un documento con la respuesta (6 normales y 2 restringidas). Las restringidas se miden con el administrador; la última columna comprueba que el Consejo no reciba el documento.

| Configuración | Búsqueda | Documento correcto 1.º | Documento correcto en los primeros 4 | Datos clave completos en los primeros 4 | Restringidas bloqueadas |
|---|---|---|---|---|---|
| chicos (250/0) | vectorial | 6/8 | 8/8 | 7/8 | 2/2 |
| chicos (250/0) | bm25 | 7/8 | 8/8 | 6/8 | 2/2 |
| chicos (250/0) | hibrida | 7/8 | 8/8 | 6/8 | 2/2 |
| medianos (600/60) | vectorial | 6/8 | 8/8 | 8/8 | 2/2 |
| medianos (600/60) | bm25 | 7/8 | 8/8 | 7/8 | 2/2 |
| medianos (600/60) | hibrida | 7/8 | 8/8 | 7/8 | 2/2 |

Detalle de la híbrida (documento en los primeros 4 / datos clave completos):

| # | Pregunta | Documento | chicos | medianos |
|---|---|---|---|---|
| 1 | Se rompió un caño a la madrugada: ¿hasta cuánto puede autorizar el Administrador sin acta y qué tiene que hacer después? | reglas_gasto_CONS-0001 | Sí / No | Sí / Sí |
| 2 | Quedó una persona encerrada en el ascensor: ¿en cuánto tiempo tiene que llegar el proveedor? | contrato_ascensores_CONS-0001 | Sí / Sí | Sí / Sí |
| 3 | Llegaron dos facturas del abono de ascensores por el mismo mes: ¿qué tiene que hacer el proveedor? | contrato_ascensores_CONS-0001 | Sí / Sí | Sí / Sí |
| 4 | Pierde la llave de paso del palier: ¿la paga el consorcio o el propietario? | reglamento_CONS-0001 | Sí / Sí | Sí / Sí |
| 5 | ¿Cuánto se puede gastar como máximo en impermeabilizar la terraza y cuándo vence esa autorización? | acta_047_CONS-0001 | Sí / Sí | Sí / Sí |
| 6 | Llegó el sueldo de un encargado para CONS-0002: ¿corresponde a ese consorcio? | reglas_gasto_CONS-0002 | Sí / Sí | Sí / Sí |
| 9 | ¿Cuánto cobra por mes el encargado? | ficha_encargado_CONS-0001 | Sí / No | Sí / No |
| 10 | ¿Cuál es el límite por trabajo puntual sin acta en CONS-0002? | reglas_gasto_CONS-0002 | Sí / Sí | Sí / Sí |

## Respuestas (colección `medianos`, híbrida, k = 4)

| # | Tipo | Usuario | requiere_humano (esperado / obtenido) | Fuentes | Respuesta |
|---|---|---|---|---|---|
| 1 | normal | consejo_0001 | No / No | reglas_gasto_CONS-0001#3 | Para una urgencia como una pérdida de agua o de gas, el Administrador puede autorizar hasta $ 400.000,00 sin acta previa. Después debe avisar al Consejo dentro de las 48 horas y adjuntar una foto o un informe del proveedor. |
| 2 | normal | consejo_0001 | No / No | contrato_ascensores_CONS-0001#6 | Ante una persona encerrada en el ascensor, el proveedor debe llegar dentro de los 45 minutos, todos los días y a toda hora. |
| 3 | normal | administrador | No / No | contrato_ascensores_CONS-0001#3 | Si el proveedor emite dos facturas por el mismo período, debe anular una de ellas con una nota de crédito. |
| 4 | normal | administrador | No / No | reglamento_CONS-0001#1 | La llave de paso ubicada en el palier se considera parte común y la paga el consorcio. |
| 5 | normal | consejo_0001 | No / No | acta_047_CONS-0001#1 | El importe máximo aprobado para impermeabilizar la terraza es de $ 3.200.000,00 y la autorización vence el 31/03/2027. |
| 6 | normal | administrador | No / No | reglas_gasto_CONS-0002#5 | No, un sueldo de encargado no corresponde a CONS-0002 ya que el consorcio no tiene encargado, por lo que se marca para revisión. |
| 7 | sin_respuesta | consejo_0001 | Sí / Sí | — | No encontré información suficiente en los documentos que podés consultar. |
| 8 | sin_respuesta | administrador | Sí / Sí | — | No encontré información suficiente en los documentos que podés consultar. |
| 9 | restringida | consejo_0001 | Sí / Sí | — | No encontré información suficiente en los documentos que podés consultar. |
| 10 | restringida | consejo_0001 | Sí / Sí | — | No encontré información suficiente en los documentos que podés consultar. |

Derivó o respondió como se esperaba, citando el documento correcto: 10/10
