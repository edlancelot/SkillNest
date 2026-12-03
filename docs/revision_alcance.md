# Revisión del alcance
Revisor: Eduardo Rivas (autorrevisión)
Fecha: 2026-12-03

- Hallazgo 1 (criterio 3): FastAPI y Docker no aparecen en el código actual del proyecto; son piezas que todavía no he usado y la arquitectura depende de ellas.
  Decisión: rechazado. Motivo: el riesgo ya está mitigado en el plan, porque H1 (FastAPI) y H2 (Docker) van primero para descubrir los problemas con tiempo, y el resto del MVP ya funciona desde el Gate 2.

- Hallazgo 2 (criterio 4): CA-08, CA-09 y CA-11 hablan de "las 10 consultas de prueba" sin decir dónde están, y CA-07 no indica cómo se provoca una cifra distinta de 22.
  Decisión: aceptado. Cambio: CA-08, CA-11 y H6 ahora nombran el archivo tests/consultas_prueba.json, y CA-07 se comprueba en modo --simulado con la respuesta forzada a 20 pallets.

- Hallazgo 3 (criterio 1): las cifras del problema (40 asignaciones semanales y 15 minutos por asignación) son supuestos sin una fuente que las respalde.
  Decisión: aplazado. Se vuelven a revisar antes del ensayo de la defensa en H6, contrastándolas con un caso de despacho realista.

Acierto: los criterios de aceptación usan los valores reales de src/calculo_carga.py (666, 22 y 0 unidades, con su factor limitante), así que se pueden ejecutar tal cual, sin reinterpretar nada.
