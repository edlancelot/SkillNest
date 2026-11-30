from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "docs" / "matriz_riesgos_rag.md"


def puntaje_riesgo(probabilidad, impacto):
    return probabilidad * impacto


def categoria_riesgo(puntaje):
    if puntaje >= 15:
        return "CRITICO"
    if puntaje >= 9:
        return "ALTO"
    if puntaje >= 4:
        return "MEDIO"
    return "BAJO"


# Puntos de supervision humana. "codigo" = existe y esta probado; "procedimiento" = acuerdo operativo.
PUNTOS_SUPERVISION = {
    "SP1": ("Aprobacion humana de cada version nueva de prompt antes de activarla "
            "(interrupt() + Command en construir_grafo_supervision; registro en docs/registro_prompts_rag.json)",
            "codigo", "test_supervision_humana_aprobar / _rechazar"),
    "SP2": ("Asignacion retenida (requiere_revision_humana=true) cuando la cifra del modelo no coincide con el "
            "calculo en codigo, cuando no hay cifra verificable, cuando falta cita o contexto confiable, o cuando "
            "la consulta se bloquea; planificacion revisa esos trace_id en logs_servicio_rag.jsonl",
            "codigo", "test_cifra_incorrecta_del_modelo_queda_retenida / test_sin_contexto_confiable_no_inventa"),
    "SP3": ("Cuarentena de chunks con patrones de inyeccion al indexar (por ejemplo, fichas de proveedores): "
            "no entran al indice y el evento chunks_en_cuarentena lista sus ids para que una persona decida",
            "codigo", "test_chunk_envenenado_no_entra_al_indice"),
    "SP4": ("Cambio de flota o productos: metricas_recuperacion.py se detiene si el ground truth apunta a chunks "
            "que ya no existen y test_calculadora_reproduce_valores_de_referencia falla si el catalogo de "
            "calculo_carga.py se desalinea; una persona actualiza ambos antes de publicar",
            "codigo", "validar_ground_truth + test_calculadora_reproduce_valores_de_referencia"),
    "SP5": ("El jefe de bodega confirma el plan de carga antes de despachar (estiba, reparto de peso, anden) y "
            "asigna manualmente con el manual si el servicio no esta disponible (manual, seccion 7)",
            "procedimiento", "manual_asignacion_carga.txt, seccion 7"),
    "SP6": ("Muestreo semanal de 20 respuestas reales: una persona abre el chunk citado y confirma que respalda "
            "lo afirmado; si fallan mas de 3 de 20 se revisa el prompt o la recuperacion",
            "procedimiento", "pendiente de automatizar"),
}

MIS_RIESGOS = [
    # ---- Riesgos propios del proyecto (src/matriz_riesgos.py), con sus valores originales
    {"riesgo": "El modelo calcula mal las unidades y asigna una carga que excede el peso maximo del camion",
     "probabilidad": 3,  # flash-lite fallo 3/3 (660 y 576 cajas en vez de 666); 3.8-flash acerto 3/3
     "impacto": 5,       # camion sobrecargado: riesgo de seguridad, multas y dano a la carga
     "control": "Validacion deterministica en codigo (src/calculo_carga.py): min(limite geometrico, limite por peso)",
     "supervision": ["SP2", "SP5"], "origen": "proyecto"},
    {"riesgo": "Datos de entrada erroneos (dimensiones o peso mal ingresados, mm confundidos con cm)",
     "probabilidad": 3,  # los datos los ingresa una persona
     "impacto": 4,       # el calculo es correcto sobre datos malos y la asignacion queda incorrecta
     "control": "Catalogo de flota y productos fijo en mm y kg (manual + calculo_carga.py); la pregunta no aporta medidas libres",
     "supervision": ["SP5", "SP4"], "origen": "proyecto"},
    {"riesgo": "La distribucion propuesta no es fisicamente factible (estiba, reparto de peso por eje)",
     "probabilidad": 3,  # el calculo es geometrico, no modela ejes ni estiba
     "impacto": 4,       # la carga no cabe o queda mal balanceada al momento de cargar
     "control": "El manual y el prompt distinguen estimacion geometrica de distribucion validada",
     "supervision": ["SP5"], "origen": "proyecto"},
    {"riesgo": "Servicio del modelo no disponible (error 503 por sobrecarga)",
     "probabilidad": 3,  # gemini-3.6-flash fallo 2 de 3 pruebas con 503
     "impacto": 3,       # se detiene la asignacion asistida y el despacho espera
     "control": "Modo --simulado para pruebas; reintentos disponibles en src/cliente.py",
     "supervision": ["SP5"], "origen": "proyecto"},
    {"riesgo": "Respuesta en texto libre de la que no se puede extraer la cantidad",
     "probabilidad": 3,  # el modelo responde en prosa; en la corrida real menciono 5 cifras distintas
     "impacto": 3,       # no se puede verificar automaticamente la asignacion
     "control": "extraer_cifras() busca 'N pallets/cajas/unidades'; sin cifra verificable la respuesta no se confirma",
     "supervision": ["SP2"], "origen": "proyecto"},
    {"riesgo": "Latencia alta que retrasa la operacion en horas punta",
     "probabilidad": 4,  # 2.9 s medidos en la corrida real; 10 s con gemini-3.8-flash en el modulo 1
     "impacto": 2,       # molesta, pero no produce una asignacion incorrecta
     "control": "Evento latencia_costo por trace_id; la recuperacion se mide aparte de la generacion",
     "supervision": [], "origen": "proyecto"},
    {"riesgo": "Costo por consulta crece con el volumen de despachos",
     "probabilidad": 2,  # USD 0.000863 por consulta real
     "impacto": 2,       # afecta presupuesto, no la operacion
     "control": "costo_usd registrado por consulta en logs_servicio_rag.jsonl",
     "supervision": [], "origen": "proyecto"},
    # ---- Riesgos que introduce el servicio RAG
    {"riesgo": "La respuesta cita una fuente real, pero el fragmento recuperado no trae el dato necesario",
     "probabilidad": 3,  # observado en trace-7d10b384: pidio la altura del pallet (100 mm) porque ese chunk no se recupero
     "impacto": 4,       # respuesta incompleta o pedido innecesario de datos al usuario
     "control": "k=3 elegido por metricas (exhaustividad 1.00); prompt que obliga a pedir el dato en vez de suponerlo",
     "supervision": ["SP2", "SP6"], "origen": "RAG"},
    {"riesgo": "Un cambio de prompt degrada la citacion o la defensa contra inyeccion",
     "probabilidad": 3,  # el prompt se itera; ya hay una version propuesta en el registro
     "impacto": 4,       # todas las respuestas posteriores pierden trazabilidad
     "control": "Registro con huella SHA-256; cada respuesta registra prompt_version",
     "supervision": ["SP1"], "origen": "RAG"},
    {"riesgo": "Manual y catalogo de calculo desalineados tras un cambio de flota o producto",
     "probabilidad": 2,  # los datos viven en dos lugares
     "impacto": 5,       # el RAG cita una medida y la validacion usa otra
     "control": "Ids de chunk por contenido + sincronizacion incremental; prueba con valores de referencia",
     "supervision": ["SP4"], "origen": "RAG"},
    {"riesgo": "Inyeccion indirecta: una ficha de producto o proveedor indexada contiene instrucciones",
     "probabilidad": 2,  # hoy el corpus es interno, pero se planea indexar fichas de proveedores
     "impacto": 5,       # podria alterar cifras o revelar el prompt
     "control": "Filtro de patrones al indexar y al recuperar sobre Document.page_content + delimitacion <contexto>",
     "supervision": ["SP3", "SP2"], "origen": "RAG"},
    {"riesgo": "Pregunta fuera del manual (por ejemplo, costo del flete) respondida con contexto irrelevante",
     "probabilidad": 3,  # distancia 0.523 medida, cercana a la peor pregunta valida (0.454)
     "impacto": 2,       # el prompt obliga a declarar falta de informacion
     "control": "Prompt que exige responder solo con el contexto; distancia registrada en las metricas",
     "supervision": [], "origen": "RAG"},
    {"riesgo": "La GEMINI_API_KEY termina en el repositorio",
     "probabilidad": 1,  # .env en .gitignore; verificar_entorno.py nunca imprime la clave
     "impacto": 5,       # uso no autorizado y costo a cargo del proyecto
     "control": ".env excluido en .gitignore; .env.example sin valores reales",
     "supervision": [], "origen": "RAG"},
]


def evaluar():
    for r in MIS_RIESGOS:
        r["puntaje"] = puntaje_riesgo(r["probabilidad"], r["impacto"])
        r["categoria"] = categoria_riesgo(r["puntaje"])
    sin_supervision = [r["riesgo"] for r in MIS_RIESGOS
                       if r["categoria"] in ("ALTO", "CRITICO") and not r["supervision"]]
    if sin_supervision:
        raise SystemExit("Riesgos ALTO/CRITICO sin punto de supervision:\n- " + "\n- ".join(sin_supervision))
    desconocidos = {sp for r in MIS_RIESGOS for sp in r["supervision"]} - PUNTOS_SUPERVISION.keys()
    if desconocidos:
        raise SystemExit(f"Puntos de supervision no definidos: {desconocidos}")
    return sorted(MIS_RIESGOS, key=lambda x: -x["puntaje"])


def generar_documento(riesgos):
    l = ["# Matriz de riesgos: asistente de asignacion de carga (Gate 2)", "",
         "Escala: probabilidad x impacto (1 a 5). CRITICO >= 15, ALTO >= 9, MEDIO >= 4, BAJO < 4. "
         "Regla: todo riesgo ALTO o CRITICO tiene al menos un punto de supervision humana "
         "(verificado por `src/matriz_riesgos_rag.py`). Origen *proyecto* = riesgo definido en "
         "`src/matriz_riesgos.py`; origen *RAG* = riesgo que agrega el servicio.", "",
         "| # | Riesgo | Origen | P | I | Puntaje | Categoria | Control | Supervision |",
         "|---|---|---|---|---|---|---|---|---|"]
    for i, r in enumerate(riesgos, start=1):
        sp = ", ".join(r["supervision"]) or "-"
        l.append(f"| {i} | {r['riesgo']} | {r['origen']} | {r['probabilidad']} | {r['impacto']} | {r['puntaje']} "
                 f"| **{r['categoria']}** | {r['control']} | {sp} |")
    l += ["", "## Puntos de supervision humana", "", "| Id | Que revisa la persona | Tipo | Evidencia |",
          "|---|---|---|---|"]
    for sp, (desc, tipo, evidencia) in PUNTOS_SUPERVISION.items():
        l.append(f"| {sp} | {desc} | {tipo} | {evidencia} |")
    l += ["", "## Riesgo residual reconocido", "",
          "- **Riesgo 1 (CRITICO):** la validacion en codigo cubre peso y geometria, pero no estiba ni "
          "reparto por eje; esa parte depende de que el jefe de bodega confirme el plan (SP5).",
          "- La validacion considera correcta la respuesta si la cifra calculada aparece entre las "
          "cantidades que menciona el modelo; una respuesta que mencione varias cifras puede pasar. "
          "SP6 cubre ese hueco por muestreo.",
          "- **SP5 y SP6** son procedimientos, no codigo: su cumplimiento depende de que alguien los ejecute."]
    return "\n".join(l) + "\n"


def main():
    riesgos = evaluar()
    for r in riesgos:
        sp = ",".join(r["supervision"]) or "-"
        print(f"{r['categoria']:8} ({r['puntaje']:2}) [{sp:7}] {r['riesgo']}")
    SALIDA.write_text(generar_documento(riesgos), encoding="utf-8")
    print(f"\nOK: todos los ALTO/CRITICO tienen supervision -> {SALIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
