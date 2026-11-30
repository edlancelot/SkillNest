# Decision de personalizacion: asistente de asignacion de carga (Gate 2)

> Alcance: este documento decide para el servicio RAG que asiste la asignacion de carga a camiones y ramplas (*Manual de Asignacion de Carga y Despacho v1.3*). La decision anterior ([decision_personalizacion.md](decision_personalizacion.md), PEFT) corresponde al clasificador de errores del Modulo 1.

## 1. El problema

Planificacion de despacho necesita saber que carga cabe en cada vehiculo considerando el tamano interior del camion o rampla, su altura y capacidad de peso, las dimensiones y el peso de los productos y pallets, la regla de no apilar y la altura de los andenes. El modelo base no conoce la flota ni los productos del centro, y cuando calcula por su cuenta se equivoca: en las pruebas del proyecto entrego cifras distintas para la misma rampla y llamo "optima validada" a una cifra incorrecta (docs/limites_metrica.md).

## 2. Metodo 1: las cinco preguntas

| Pregunta | Respuesta | Evidencia |
|---|---|---|
| `informacion_cambia_seguido` | Si | La flota, los productos y los andenes cambian: entran camiones nuevos, se agregan SKU y se habilitan andenes. El manual esta versionado (v1.3) y el indice se actualiza solo con los chunks modificados (test_actualizacion_incremental_del_indice), sin reentrenar nada. |
| `problema_de_formato_o_tono` | No | Los errores observados son de calculo, no de formato: el modelo dio 11, 13, 20 y 22 pallets para la misma rampla (docs/limites_metrica.md) y flash-lite dio 660 y 576 cajas en vez de 666 (docs/decision-arquitectura.md). En la corrida real (trace-7d10b384) respondio en espanol, con el formato pedido y citando [n]. |
| `dataset_grande_y_de_calidad` | No | Hay 25 casos con respuesta de referencia (src/precision.py) y 10 revisados a mano (docs/revision_manual.json): muy lejos de los cientos de ejemplos que pide un ajuste. |
| `presupuesto_limitado_o_iterar_rapido` | Si | Una consulta real cuesta USD 0.000863 y tarda 2.9 s. Cambiar un dato de la flota es editar el manual y reindexar un chunk, no repetir un entrenamiento. |
| `necesita_multiples_variantes` | No | Un solo asistente para un solo centro de distribucion y un solo publico (planificacion de despacho y jefes de bodega). |

Puntaje: **RAG: 5**, **PEFT: 1**, **Fine-tuning completo: 0**

## 3. Metodo 2: matriz ponderada de criterios propios

| Criterio | Peso | RAG | Fine-tuning | PEFT | Por que |
|---|---|---|---|---|---|
| Actualizar datos de flota, productos y andenes | 0.25 | 5 | 1 | 2 | RAG reindexa solo lo modificado; FT y PEFT exigen reentrenar cada vez que entra un camion o un SKU. |
| Citar la fuente de cada dato (criterio no compensable) | 0.25 | 5 | 1 | 1 | Solo RAG sabe de que seccion del manual salio cada medida; un modelo ajustado no puede citar. |
| Datos disponibles para implementarla hoy | 0.20 | 5 | 1 | 2 | RAG necesita el manual (lo hay); FT/PEFT necesitan cientos de pares etiquetados (hay 25). |
| Costo inicial y de mantencion | 0.15 | 4 | 1 | 3 | RAG paga embeddings y tokens de contexto; FT paga GPU, etiquetado y reentrenamientos. |
| Latencia por consulta | 0.10 | 3 | 5 | 4 | RAG suma ~1 s de recuperacion y un prompt mas largo; un modelo ajustado responde directo. |
| Exactitud de los calculos de capacidad | 0.05 | 3 | 2 | 2 | Ninguna tecnica garantiza aritmetica correcta: se resuelve con validacion en codigo (src/calculo_carga.py). RAG aporta ademas las medidas exactas como entrada. |
| **Total ponderado (sobre 5)** | 1.00 | **4.55** | **1.45** | **2.1** | |

## 4. Tecnica elegida y por que

Elijo **RAG + validacion deterministica en codigo**. Los dos metodos coinciden en RAG. Al modelo le falta *conocimiento* que cambia (flota, productos, andenes), no *comportamiento*; y sus errores de aritmetica no los corrige ninguna tecnica de personalizacion, sino un calculo en codigo que contrasta cada cifra antes de darla por buena.

- **Contra fine-tuning completo:** hay 25 casos de referencia y no cientos; cada camion o SKU nuevo obligaria a reentrenar; y un modelo ajustado no puede citar la seccion del manual de la que salio una medida, lo que incumple un criterio no compensable.
- **Contra PEFT:** es mas barato, pero resuelve formato y tono, que hoy no fallan. No aporta trazabilidad ni corrige los calculos.
- **Costo que acepto con RAG:** prompt mas largo y ~1 s de recuperacion. Con USD 0.0009 por consulta es aceptable para la operacion de despacho.

## 5. Evidencia de que la decision funciona

- Recuperacion medida sobre el corpus propio (docs/metricas_recuperacion.json): con k=3, exhaustividad 1.00 en las 8 preguntas con respuesta; con k=2 baja a 0.94. Por eso el servicio usa k=3.
- Corrida real trace-7d10b384: la respuesta cito 3 fragmentos y la validacion en codigo confirmo 22 pallets, 17600 kg, limitante geometria.
- Debilidad observada en esa misma corrida: el modelo pidio la altura del pallet aunque el manual la define (100 mm), porque ese fragmento no quedo entre los 3 recuperados. Es una falla de recuperacion, no de personalizacion, y queda registrada en la matriz de riesgos.

## 6. Que cambiaria la decision

- Si al revisar 20 respuestas reales mas del 15 % (3 de 20) no cumple el formato pedido, combinaria **RAG + PEFT**: RAG aporta los datos y la cita, el adapter fija el formato.
- Si el catalogo dejara de cambiar y se acumularan mas de 200 pares pregunta-respuesta revisados por jefes de bodega, reevaluaria PEFT para bajar la latencia.

## 7. Que se necesita para ejecutarla

Ya esta ejecutada: indice persistido en `indice_gate2/` (16 chunks, `gemini-embedding-001`), servicio en `src/servicio_rag.py` y calculo en `src/calculo_carga.py`. Cuando cambie la flota o un producto hay que actualizar **dos lugares**: `manual_asignacion_carga.txt` (lo que el RAG cita) y el catalogo de `src/calculo_carga.py` (lo que valida). La prueba `test_calculadora_reproduce_valores_de_referencia` y `src/metricas_recuperacion.py` avisan si quedan desalineados.
