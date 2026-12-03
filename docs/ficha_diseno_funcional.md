# Ficha de Diseño Funcional

## 1. Problema de negocio
El equipo de despacho de un centro de distribución ficticio arma a mano unas 40 asignaciones de carga semanales (estimación), cruzando las medidas interiores y la capacidad de peso de camiones y ramplas con las dimensiones de productos y pallets, la regla de no apilar y la altura de los andenes, todo buscado en un manual de despacho. Cada asignación toma cerca de 15 minutos, unas 10 horas semanales del equipo (estimación), y dos personas pueden llegar a cifras distintas para el mismo vehículo. Un error obliga a reprogramar el despacho o a enviar un vehículo subutilizado. Se espera que cualquier integrante del equipo obtenga en menos de un minuto la cantidad máxima de unidades que caben en un vehículo, con el factor que la limita y la sección del manual que la respalda.

## 2. Requerimientos y alcance (MVP)
### Requerimientos funcionales
- RF-01: El usuario envía una pregunta de texto a un endpoint de consulta y recibe una respuesta en JSON.
- RF-02: Cada respuesta incluye al menos una fuente citada con el archivo, la sección del manual y el identificador del fragmento.
- RF-03: Cuando la pregunta pide una cantidad, el servicio calcula en código la capacidad máxima del vehículo (el menor entre el límite geométrico y el límite por peso), informa el factor limitante y retiene la asignación para revisión humana si la cifra de la respuesta no coincide con la calculada.
- RF-04: El servicio informa los andenes compatibles con un vehículo según la altura de su piso de carga.
- RF-05: Una persona aprueba o rechaza cada nueva versión del prompt antes de que se active en el servicio.
- RF-06: Una interfaz web muestra en 3D cómo quedan ubicados los pallets dentro del vehículo.
- RF-07: El servicio lee la flota y los pedidos desde el sistema de gestión de transporte real de la empresa.
### Requerimientos no funcionales
- RNF-01: El endpoint de consulta responde en menos de 8 segundos en al menos 9 de cada 10 consultas de prueba.
- RNF-02: La capacidad entregada coincide con la calculada en código en los 3 casos de referencia del README (C6 con cajas P-400: 666; R15 con pallets P-2494: 22; C6 con pallets P-2494: 0), es decir, 3 de 3.
- RNF-03: La exhaustividad (recall) de la recuperación con k=3 es de al menos 0.9 sobre las 9 preguntas del conjunto de src/metricas_recuperacion.py.
- RNF-04: En los registros de las 10 consultas de prueba, ninguna línea contiene el texto completo de la pregunta ni de los fragmentos, solo longitudes, hashes e identificadores.
- RNF-05: El servicio levanta desde cero en un contenedor, siguiendo el README, en menos de 10 minutos.
### Alcance
Imprescindible: RF-01, RF-02, RF-03
Deseable: RF-04, RF-05
Fuera de alcance: RF-06 (no hay frontend en el programa), RF-07 (requiere sistemas y datos reales)

Comprobación de presupuesto (presupuesto/presupuesto_alcance.py, 20 h disponibles, 30 % de reserva para pruebas y documentación, 20 % de imprevistos y factor 1,5 por tecnología nueva): se piden 45,0 h y el presupuesto neto es de 10,0 h. Entran los tres imprescindibles, el contenedor de RNF-05 (3,0 h) y RF-04, con 9,0 h en total, y quedan cubiertas las capas API, RAG y contenedor. RF-05 queda como deseable porque no cabe (3,0 h): solo entra si sobra tiempo.

## 3. Arquitectura de la solución
Diagrama: docs/diagrama_arquitectura.png
- Modelo: Gemini (gemini-3.5-flash-lite para respuestas y gemini-embedding-001 para embeddings) mediante API, con la clave GEMINI_API_KEY en el archivo .env.
- Vector store: Chroma persistido en la carpeta indice_gate2/, con actualización incremental cuando cambia el manual.
- Orquestación: filtro de inyección, recuperación (k=3), generación con citas y validación con la Calculadora de capacidad (src/calculo_carga.py); la aprobación humana de prompts y asignaciones retenidas se coordina con LangGraph.
- Exposición: servicio FastAPI con un endpoint de consulta POST /consulta.
- Empaquetado: imagen Docker con indice_gate2/ montado como volumen y el archivo .env inyectado al ejecutar, nunca copiado en la imagen.

## 4. Criterios de aceptación
- CA-01 (RF-01): Al enviar la pregunta "¿Cuántas cajas P-400 caben en el camión C6?" al endpoint de consulta, la respuesta es un JSON con los campos "respuesta", "fuentes" y "requiere_revision_humana".
- CA-02 (RF-01): Al enviar una pregunta vacía ("") al endpoint de consulta, el servicio responde con un mensaje de error en JSON y no entrega ninguna cifra de capacidad.
- CA-03 (RF-02): Para la pregunta de CA-01, "fuentes" contiene al menos una entrada con el archivo "manual_asignacion_carga.txt", la sección del manual y el identificador del fragmento.
- CA-04 (RF-02): Ante la pregunta "¿Cuál es el precio del combustible diésel?", que el manual no cubre, la respuesta dice que no tiene información suficiente en el manual y "fuentes" va vacía.
- CA-05 (RF-03): Para la pregunta "¿Cuántos pallets P-2494 caben en la rampla R15?", la validación informa 22 unidades con factor limitante "geometria".
- CA-06 (RF-03): Para la pregunta "¿Cuántos pallets P-2494 caben en el camión C6?", la validación informa 0 unidades con factor limitante "altura".
- CA-07 (RF-03): En modo simulado (--simulado), con la respuesta generada forzada a 20 pallets para la pregunta "¿Cuántos pallets P-2494 caben en la rampla R15?", "requiere_revision_humana" es true y la respuesta indica que la asignación queda retenida para revisión humana.
- CA-08 (RNF-01): En las 10 consultas de prueba del archivo tests/consultas_prueba.json, al menos 9 responden en menos de 8 segundos.
- CA-09 (RNF-02): En los 3 casos de referencia del README, la capacidad entregada es 666, 22 y 0 unidades respectivamente: 3 de 3 coinciden.
- CA-10 (RNF-03): Al medir la recuperación sobre las 9 preguntas de src/metricas_recuperacion.py, la exhaustividad con k=3 es de al menos 0.9.
- CA-11 (RNF-04): Tras ejecutar las 10 consultas de prueba de tests/consultas_prueba.json, ninguna línea del registro contiene el texto completo de una pregunta ni de un fragmento del manual.
- CA-12 (RNF-05): Siguiendo solo el README en un equipo limpio, el servicio responde a CA-01 a los 10 minutos o antes desde el inicio.
- CA-13 (RF-04): Para la pregunta "¿En qué andenes puede cargar la rampla R15?", la respuesta menciona el Anden 2 y el Anden 3, y no menciona el Anden 1.

## 5. Plan de construcción por hitos
Horas disponibles: 20 h
Margen de imprevistos: 4 h
- H1 (3 h): Servicio FastAPI con el endpoint de consulta que responde en JSON. Cubre: RF-01. Se comprueba con: CA-01, CA-02.
- H2 (3 h): Servicio empaquetado en un contenedor Docker que levanta con un comando. Cubre: RNF-05. Se comprueba con: CA-12.
- H3 (1 h): Respuestas del endpoint con fuentes citadas desde el índice persistido. Cubre: RF-02. Se comprueba con: CA-03, CA-04.
- H4 (1 h): Respuestas del endpoint con la capacidad validada en código y retención para revisión humana. Cubre: RF-03. Se comprueba con: CA-05, CA-06, CA-07.
- H5 (1 h): Respuestas del endpoint con los andenes compatibles de cada vehículo. Cubre: RF-04. Se comprueba con: CA-13.
- H6 (6 h): Pruebas, documentación y ensayo de la defensa, con el conjunto de 10 consultas de prueba en tests/consultas_prueba.json. Cubre: RNF-01, RNF-02, RNF-03, RNF-04. Se comprueba con: CA-08, CA-09, CA-10, CA-11.

Orden: FastAPI y Docker son tecnología nueva y van primero (H1 y H2) para descubrir problemas con tiempo; RF-02, RF-03 y RF-04 ya funcionan en el Gate 2 y solo se exponen por el endpoint. Los hitos suman 15 h, bajo el tope de 16 h (20 h menos 4 h de margen). RF-05 (deseable, 3 h) no tiene hito: entra solo si un hito termina antes de lo previsto.
