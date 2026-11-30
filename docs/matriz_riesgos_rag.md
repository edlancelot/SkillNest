# Matriz de riesgos: asistente de asignacion de carga (Gate 2)

Escala: probabilidad x impacto (1 a 5). CRITICO >= 15, ALTO >= 9, MEDIO >= 4, BAJO < 4. Regla: todo riesgo ALTO o CRITICO tiene al menos un punto de supervision humana (verificado por `src/matriz_riesgos_rag.py`). Origen *proyecto* = riesgo definido en `src/matriz_riesgos.py`; origen *RAG* = riesgo que agrega el servicio.

| # | Riesgo | Origen | P | I | Puntaje | Categoria | Control | Supervision |
|---|---|---|---|---|---|---|---|---|
| 1 | El modelo calcula mal las unidades y asigna una carga que excede el peso maximo del camion | proyecto | 3 | 5 | 15 | **CRITICO** | Validacion deterministica en codigo (src/calculo_carga.py): min(limite geometrico, limite por peso) | SP2, SP5 |
| 2 | Datos de entrada erroneos (dimensiones o peso mal ingresados, mm confundidos con cm) | proyecto | 3 | 4 | 12 | **ALTO** | Catalogo de flota y productos fijo en mm y kg (manual + calculo_carga.py); la pregunta no aporta medidas libres | SP5, SP4 |
| 3 | La distribucion propuesta no es fisicamente factible (estiba, reparto de peso por eje) | proyecto | 3 | 4 | 12 | **ALTO** | El manual y el prompt distinguen estimacion geometrica de distribucion validada | SP5 |
| 4 | La respuesta cita una fuente real, pero el fragmento recuperado no trae el dato necesario | RAG | 3 | 4 | 12 | **ALTO** | k=3 elegido por metricas (exhaustividad 1.00); prompt que obliga a pedir el dato en vez de suponerlo | SP2, SP6 |
| 5 | Un cambio de prompt degrada la citacion o la defensa contra inyeccion | RAG | 3 | 4 | 12 | **ALTO** | Registro con huella SHA-256; cada respuesta registra prompt_version | SP1 |
| 6 | Manual y catalogo de calculo desalineados tras un cambio de flota o producto | RAG | 2 | 5 | 10 | **ALTO** | Ids de chunk por contenido + sincronizacion incremental; prueba con valores de referencia | SP4 |
| 7 | Inyeccion indirecta: una ficha de producto o proveedor indexada contiene instrucciones | RAG | 2 | 5 | 10 | **ALTO** | Filtro de patrones al indexar y al recuperar sobre Document.page_content + delimitacion <contexto> | SP3, SP2 |
| 8 | Servicio del modelo no disponible (error 503 por sobrecarga) | proyecto | 3 | 3 | 9 | **ALTO** | Modo --simulado para pruebas; reintentos disponibles en src/cliente.py | SP5 |
| 9 | Respuesta en texto libre de la que no se puede extraer la cantidad | proyecto | 3 | 3 | 9 | **ALTO** | extraer_cifras() busca 'N pallets/cajas/unidades'; sin cifra verificable la respuesta no se confirma | SP2 |
| 10 | Latencia alta que retrasa la operacion en horas punta | proyecto | 4 | 2 | 8 | **MEDIO** | Evento latencia_costo por trace_id; la recuperacion se mide aparte de la generacion | - |
| 11 | Pregunta fuera del manual (por ejemplo, costo del flete) respondida con contexto irrelevante | RAG | 3 | 2 | 6 | **MEDIO** | Prompt que exige responder solo con el contexto; distancia registrada en las metricas | - |
| 12 | La GEMINI_API_KEY termina en el repositorio | RAG | 1 | 5 | 5 | **MEDIO** | .env excluido en .gitignore; .env.example sin valores reales | - |
| 13 | Costo por consulta crece con el volumen de despachos | proyecto | 2 | 2 | 4 | **MEDIO** | costo_usd registrado por consulta en logs_servicio_rag.jsonl | - |

## Puntos de supervision humana

| Id | Que revisa la persona | Tipo | Evidencia |
|---|---|---|---|
| SP1 | Aprobacion humana de cada version nueva de prompt antes de activarla (interrupt() + Command en construir_grafo_supervision; registro en docs/registro_prompts_rag.json) | codigo | test_supervision_humana_aprobar / _rechazar |
| SP2 | Asignacion retenida (requiere_revision_humana=true) cuando la cifra del modelo no coincide con el calculo en codigo, cuando no hay cifra verificable, cuando falta cita o contexto confiable, o cuando la consulta se bloquea; planificacion revisa esos trace_id en logs_servicio_rag.jsonl | codigo | test_cifra_incorrecta_del_modelo_queda_retenida / test_sin_contexto_confiable_no_inventa |
| SP3 | Cuarentena de chunks con patrones de inyeccion al indexar (por ejemplo, fichas de proveedores): no entran al indice y el evento chunks_en_cuarentena lista sus ids para que una persona decida | codigo | test_chunk_envenenado_no_entra_al_indice |
| SP4 | Cambio de flota o productos: metricas_recuperacion.py se detiene si el ground truth apunta a chunks que ya no existen y test_calculadora_reproduce_valores_de_referencia falla si el catalogo de calculo_carga.py se desalinea; una persona actualiza ambos antes de publicar | codigo | validar_ground_truth + test_calculadora_reproduce_valores_de_referencia |
| SP5 | El jefe de bodega confirma el plan de carga antes de despachar (estiba, reparto de peso, anden) y asigna manualmente con el manual si el servicio no esta disponible (manual, seccion 7) | procedimiento | manual_asignacion_carga.txt, seccion 7 |
| SP6 | Muestreo semanal de 20 respuestas reales: una persona abre el chunk citado y confirma que respalda lo afirmado; si fallan mas de 3 de 20 se revisa el prompt o la recuperacion | procedimiento | pendiente de automatizar |

## Riesgo residual reconocido

- **Riesgo 1 (CRITICO):** la validacion en codigo cubre peso y geometria, pero no estiba ni reparto por eje; esa parte depende de que el jefe de bodega confirme el plan (SP5).
- La validacion considera correcta la respuesta si la cifra calculada aparece entre las cantidades que menciona el modelo; una respuesta que mencione varias cifras puede pasar. SP6 cubre ese hueco por muestreo.
- **SP5 y SP6** son procedimientos, no codigo: su cumplimiento depende de que alguien los ejecute.
