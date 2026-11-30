# Asistente RAG de asignación de carga

Proyecto de la Especialización en Desarrollo con IA Generativa (Accenture). Entrega del **Gate 2: Integración y orquestación**.

Un asistente que ayuda a **asignar carga a camiones y ramplas**. Toma en cuenta el tamaño interior y la altura de cada vehículo, su capacidad de peso, las dimensiones y el peso de los productos y pallets, la regla de no apilar y la altura de los andenes. Responde usando el *Manual de Asignación de Carga y Despacho* ([manual_asignacion_carga.txt](manual_asignacion_carga.txt)) con RAG, **cita la fuente de cada dato** y, cuando la pregunta pide una cantidad, **valida en código** la cifra del modelo antes de darla por buena.

## Contenido

- [Qué hace el servicio](#qué-hace-el-servicio)
- [Requisitos previos](#requisitos-previos)
- [Instalación](#instalación)
- [Uso: indexar y consultar](#uso-indexar-y-consultar)
- [Verificar el Gate 2](#verificar-el-gate-2)
- [Dónde está cada pieza del Gate 2](#dónde-está-cada-pieza-del-gate-2)
- [Estructura de carpetas](#estructura-de-carpetas)
- [Solución de problemas](#solución-de-problemas)
- [Reglas que se mantienen durante todo el programa](#reglas-que-se-mantienen-durante-todo-el-programa)
- [Registro del ensayo de instalación limpia](#registro-del-ensayo-de-instalación-limpia)

## Qué hace el servicio

Cada consulta pasa por estas etapas, todas con el mismo `trace_id`:

```text
pregunta ─► filtro de inyección ─► recuperación (Chroma, k=3) ─► filtro sobre cada Document
        ─► prompt activo (versionado) ─► Gemini ─► validación de citas [n]
        ─► validación de capacidad en código (calculo_carga.py) ─► respuesta + Fuentes
```

- **Corpus del dominio.** Flota (camión rígido C6 y rampla R15), pallets y productos (P-2494 paletizado, P-400 en caja), reglas de carga, cálculo de capacidad, clasificación por m³, andenes y despacho.
- **Validación en código.** El modelo se equivoca en aritmética: en las pruebas del proyecto dio 11, 13, 20 y 22 pallets para la misma rampla. Por eso [src/calculo_carga.py](src/calculo_carga.py) calcula el máximo como `min(límite geométrico, límite por peso)` y, si la cifra del modelo no coincide, **retiene la asignación para revisión humana**.
- **Índice persistido e incremental.** Vive en `indice_gate2/` y no se reconstruye en cada corrida. Si el manual cambia, solo se agregan los chunks nuevos y se borran los obsoletos.
- **Citación verificable.** La respuesta trae `[n]` y un bloque `Fuentes` con archivo, sección y `chunk_id`.
- **Logs JSON sin contenido crudo.** Solo registran longitudes, hashes, ids y cifras de la validación.
- **Supervisión humana.** Ninguna versión nueva del prompt se activa sin aprobación (`interrupt()` + `Command` de LangGraph).

Valores de referencia que el servicio debe reproducir:

| Caso | Capacidad | Factor limitante |
|---|---|---|
| Camión C6 (6000×2400×2400 mm, 8000 kg) con cajas P-400 (400×300×250 mm, 12 kg) | **666 cajas, 7992 kg** (por volumen cabrían 1152) | peso |
| Rampla R15 (15685×2507×2599 mm, 25000 kg) con pallets P-2494 (1400×1200 mm, 100 + 2494 mm de alto) | **22 pallets, 17600 kg** (11 filas de 2; holgura de 5 mm bajo el techo) | geometría |
| Camión C6 con pallets P-2494 | **0**: 2594 mm de alto no caben en 2400 mm | altura |

## Requisitos previos

- **Git**.
- **Python 3.10 o superior**. Verifica tu versión con `python --version`.
- Una **llave de API de Gemini** (se obtiene en [Google AI Studio](https://aistudio.google.com/apikey)). Es opcional: sin llave, el servicio corre en modo simulado.

## Instalación

1. Clona el repositorio y entra a la carpeta:

   ```bash
   git clone https://github.com/edlancelot/SkillNest
   cd SkillNest
   ```

2. Crea el entorno virtual con `python -m venv venv` y actívalo:

   | Sistema / terminal | Comando |
   |---|---|
   | macOS / Linux | `source venv/bin/activate` |
   | Windows PowerShell | `venv\Scripts\Activate.ps1` |
   | Windows Git Bash | `source venv/Scripts/activate` |
   | Windows CMD | `venv\Scripts\activate.bat` |

   > Si PowerShell bloquea la ejecución de scripts, ejecuta primero:
   > `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned`

   Sabrás que quedó activo cuando veas `(venv)` al inicio de la línea.

3. Instala las dependencias:

   ```bash
   pip install -r requirements.txt
   ```

4. Copia `.env.example` como `.env` y pon tu llave real:

   ```bash
   cp .env.example .env              # macOS / Linux / Git Bash
   Copy-Item .env.example .env       # PowerShell
   ```

   ```env
   GEMINI_API_KEY=tu_llave_aqui
   ```

   > ⚠️ `.env` contiene tu credencial y está excluido en `.gitignore`. Compruébalo con `git status`: `.env` no debe aparecer.

5. Comprueba el entorno. El script muestra las versiones y si la llave está definida, sin imprimirla nunca:

   ```bash
   python src/verificar_entorno.py
   ```

   En una instalación nueva, el script avisa `Pendiente: indexar el corpus` hasta que corras el servicio por primera vez (paso siguiente).

## Uso: indexar y consultar

Todos los comandos se ejecutan **desde la raíz del proyecto** con el entorno activo. En macOS y Linux, `python` puede llamarse `python3`.

### Corrida completa (indexa si hace falta, consulta y pasa por la supervisión)

```bash
python src/servicio_rag.py
```

La primera corrida crea el índice (`indice_creado`) y las siguientes lo reutilizan (`indice_reutilizado`). Salida real resumida (el `trace_id` cambia en cada ejecución):

```text
{"evento": "indice_reutilizado", "trace_id": "trace-7d10b384", "n_chunks": 16, "agregados": 0, "eliminados": 0}
{"evento": "consulta_recibida", "trace_id": "trace-7d10b384", "pregunta_len": 70, "pregunta_hash": "17308e9d621a"}
{"evento": "documentos_recuperados", "trace_id": "trace-7d10b384", "n": 3, "ids": ["manual_asignacion_carga-s4-b8ba534cad65", ...]}
{"evento": "consumo_llm", "trace_id": "trace-7d10b384", "modo": "real", "input_tokens": 569, "output_tokens": 277, ...}
{"evento": "validacion_calculo", "trace_id": "trace-7d10b384", "vehiculo": "R15", "carga": "P-2494", "maximo_calculado": 22, "coincide": true, ...}
{"evento": "latencia_costo", "trace_id": "trace-7d10b384", "tiempo_total_ms": 2927.05, "costo_usd": 0.000863, ...}
--- respuesta completa del servicio ---
{
  "respuesta": "... Con 1400 mm en el sentido del largo caben 11 filas de 2 pallets a lo ancho, es decir, 22 pallets [3]. ...
                Validacion en codigo: OK (maximo calculado 22 unidades, 17600 kg, limitante: geometria).
                Fuentes:
                [1] manual_asignacion_carga.txt - 4. Cálculo de Capacidad ...",
  "validacion": {"vehiculo": "R15", "carga": "P-2494", "maximo_unidades": 22, "limitante": "geometria", "coincide": true, ...},
  ...
}
--- punto de supervision humana ---
pausado, pendiente: {'motivo': 'aprobar nueva version de prompt en produccion', 'huella_propuesta': '2de2b8215854', ...}
Aprobar version 2de2b8215854? [s/N]:
...
Proceso terminado sin errores.
```

### Opciones

| Comando | Qué hace |
|---|---|
| `python src/servicio_rag.py --pregunta "¿Cuántas cajas P-400 caben en el camión C6?"` | Consulta con tu propia pregunta |
| `python src/servicio_rag.py --pregunta "¿En qué andenes puede cargar la rampla R15?"` | Pregunta sin cálculo: responde y cita, sin validación de capacidad |
| `python src/servicio_rag.py --simulado` | Embeddings y modelo simulados: sin API y sin costo (los tokens quedan marcados como `estimado_simulado`) |
| `python src/servicio_rag.py --decision aprobar` | Responde el punto de supervisión sin teclado (`aprobar` o `rechazar`). Sin terminal y sin esta opción, **no se activa nada** |
| `python src/calculo_carga.py` | Muestra la capacidad calculada para cada combinación de vehículo y carga, y los andenes compatibles |

### Actualizar la flota o los productos

Los datos viven en **dos lugares** que deben coincidir:

1. `manual_asignacion_carga.txt`: lo que el RAG recupera y cita. Respeta las secciones `## N. Título`.
2. El catálogo de `src/calculo_carga.py` (`VEHICULOS`, `CARGAS`, `ANDENES`): lo que usa la validación.

Después de editar, corre el servicio (el evento `indice_actualizado` informa cuántos chunks cambiaron) y `python tests/test_gate2.py`. Para reindexar desde cero, borra `indice_gate2/` y corre el servicio.

## Verificar el Gate 2

| Comando | Qué verifica | ¿Usa API? |
|---|---|---|
| `python tests/test_gate2.py` | Los 4 criterios no compensables, la actualización incremental, el filtro de inyección y la validación de capacidad (14 pruebas) | No |
| `python src/metricas_recuperacion.py` | Precisión y exhaustividad con k=1, 2 y 3 sobre 9 preguntas del manual de carga | Sí (embeddings) |
| `python src/decision_personalizacion_rag.py` | Regenera la decisión RAG vs fine-tuning vs PEFT | No |
| `python src/matriz_riesgos_rag.py` | Regenera la matriz y falla si un riesgo ALTO o CRÍTICO no tiene supervisión | No |

## Dónde está cada pieza del Gate 2

| Pieza | Código | Evidencia |
|---|---|---|
| Indexación persistida e incremental (Bloque 25) | `cargar_indice` en [src/servicio_rag.py](src/servicio_rag.py) | `indice_gate2/`, `test_actualizacion_incremental_del_indice` |
| Recuperación con citación (Bloque 27) | `responder` en [src/servicio_rag.py](src/servicio_rag.py) | `test_respuestas_citan_fuente` |
| Precisión y exhaustividad sobre el corpus propio (Bloque 27) | [src/metricas_recuperacion.py](src/metricas_recuperacion.py) | [docs/metricas_recuperacion.json](docs/metricas_recuperacion.json), [resultados_evaluacion_rag.txt](resultados_evaluacion_rag.txt) |
| Costo y latencia (Bloque 28) | evento `latencia_costo`; [src/registro_rag.py](src/registro_rag.py) | Corrida real `trace-7d10b384` en `logs_servicio_rag.jsonl` |
| Decisión de personalización (Bloque 30) | [src/decision_personalizacion_rag.py](src/decision_personalizacion_rag.py) | [docs/decision_personalizacion_rag.md](docs/decision_personalizacion_rag.md) |
| Logging estructurado con `trace_id` y consumo (Bloque 31) | `evento` en [src/servicio_rag.py](src/servicio_rag.py) | `logs_servicio_rag.jsonl`, `test_logs_sin_contenido_crudo` |
| Filtro de inyección sobre `Document` (Bloque 31) | [src/prevencion_prompt_inyection.py](src/prevencion_prompt_inyection.py) aplicado en `cargar_indice` y `responder` | `test_filtro_descarta_document_con_inyeccion`, `test_chunk_envenenado_no_entra_al_indice` |
| Versiones de prompt y supervisión humana (Bloque 32) | `construir_grafo_supervision` en [src/servicio_rag.py](src/servicio_rag.py) | [docs/registro_prompts_rag.json](docs/registro_prompts_rag.json), `test_supervision_humana_*` |
| Matriz de riesgos (Bloque 32) | [src/matriz_riesgos_rag.py](src/matriz_riesgos_rag.py), a partir de [src/matriz_riesgos.py](src/matriz_riesgos.py) | [docs/matriz_riesgos_rag.md](docs/matriz_riesgos_rag.md) |
| Validación de capacidad en código | [src/calculo_carga.py](src/calculo_carga.py) | `test_calculadora_reproduce_valores_de_referencia`, `test_cifra_incorrecta_del_modelo_queda_retenida` |

## Estructura de carpetas

```text
.
├── manual_asignacion_carga.txt        corpus del servicio RAG (flota, productos, reglas, andenes)
├── indice_gate2/                      vector store Chroma persistido (se crea al correr el servicio)
├── logs_servicio_rag.jsonl            logs JSON del servicio (se crea al correr)
├── src/
│   ├── servicio_rag.py                servicio completo del Gate 2
│   ├── calculo_carga.py               cálculo determinístico de capacidad (validación en código)
│   ├── metricas_recuperacion.py       precisión / exhaustividad sobre el corpus propio
│   ├── decision_personalizacion_rag.py
│   ├── matriz_riesgos_rag.py
│   ├── verificar_entorno.py           chequeo previo a la corrida final
│   ├── prevencion_prompt_inyection.py filtro de patrones de inyección (Bloque 31)
│   ├── registro_rag.py                cronómetro por etapa y cálculo de costo (Bloque 28)
│   ├── rag_indexer.py / evaluador_rag.py   piezas de U2.5 reutilizadas por el servicio
│   └── ...                            ejercicios del Módulo 1 (cliente de Gemini, evaluación de modelos)
├── docs/                              decisiones, métricas, matriz de riesgos, registro de prompts
├── tests/
│   ├── test_gate2.py                  verificación del Gate 2
│   └── ...                            pruebas del Módulo 1
├── requirements.txt
├── .env.example
└── .gitignore
```

## Solución de problemas

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| `ModuleNotFoundError` (`langgraph`, `langchain_chroma`…) | El entorno virtual no está activo o faltan dependencias | Actívalo y ejecuta `pip install -r requirements.txt` |
| `AVISO: sin GEMINI_API_KEY, se ejecuta en modo SIMULADO` | `.env` no existe o la variable está vacía | Revisa el paso 4 de la instalación |
| `Validacion en codigo: NO COINCIDE` en la respuesta | La cifra del modelo no es la calculada (o no dio ninguna cifra) | Es el comportamiento esperado: la asignación queda retenida para revisión humana |
| `test_calculadora_reproduce_valores_de_referencia` falla | Cambiaste el catálogo de `calculo_carga.py` | Actualiza también el manual y los valores de referencia de la prueba |
| `El ground truth apunta a chunks que ya no existen` | Cambiaste el manual y los ids de chunk cambiaron | Revisa los chunks nuevos y actualiza `CASOS` en `src/metricas_recuperacion.py` |
| `Collection expecting embedding with dimension of ...` | Se abrió un índice con otro modelo de embeddings | El servicio usa colecciones separadas para el modo real y el simulado; si cambiaste de modelo, borra `indice_gate2/` y vuelve a correr |
| El punto de supervisión no pregunta nada y rechaza | El servicio se ejecutó sin terminal interactiva | Usa `--decision aprobar` o `--decision rechazar` |
| Error 503 o 429 de Gemini | Sobrecarga del servicio o límite de uso | Espera unos segundos y reintenta, o usa `--simulado` |

## Reglas que se mantienen durante todo el programa

- Ningún secreto (contraseña, llave de API, token) va escrito directamente en el código ni en ningún archivo que se suba al repositorio.
- Cada proyecto nuevo tiene su propio entorno virtual: no se comparten dependencias entre proyectos distintos.
- Todo el trabajo que se entrega en este programa vive en un repositorio de GitHub, sin excepción.

## Registro del ensayo de instalación limpia

| Fecha | Encontrado | Corregido | Resultado tras la corrección |
|---|---|---|---|
| 23/10/2026 | Observación de un compañero: en su equipo el entorno virtual se creó como `.venv` (con punto), por lo que `venv\Scripts\Activate.ps1` no le funcionó. | Pendiente: solo se deja como observación. El comando `python -m venv venv` crea la carpeta `venv` (sin punto); si tu entorno quedó como `.venv`, usa `.venv\Scripts\Activate.ps1`. | Sin cambios en los pasos de instalación. |
