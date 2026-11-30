from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "docs" / "decision_personalizacion_rag.md"
TECNICAS = ["RAG", "Fine-tuning completo", "PEFT"]


# ---------- Metodo 1: las cinco preguntas de la leccion
def recomendar_estrategia(respuestas):
    puntos = {t: 0 for t in TECNICAS}
    if respuestas["informacion_cambia_seguido"]:
        puntos["RAG"] += 3
    if respuestas["problema_de_formato_o_tono"]:
        puntos["PEFT"] += 2
        puntos["Fine-tuning completo"] += 1
    if respuestas["dataset_grande_y_de_calidad"]:
        puntos["Fine-tuning completo"] += 2
        puntos["PEFT"] += 1
    if respuestas["presupuesto_limitado_o_iterar_rapido"]:
        puntos["RAG"] += 2
        puntos["PEFT"] += 1
    if respuestas["necesita_multiples_variantes"]:
        puntos["PEFT"] += 2
    return puntos


# Cada respuesta va con la evidencia del propio proyecto que la sustenta.
RESPUESTAS = {
    "informacion_cambia_seguido": (True,
        "La flota, los productos y los andenes cambian: entran camiones nuevos, se agregan SKU y "
        "se habilitan andenes. El manual esta versionado (v1.3) y el indice se actualiza solo con "
        "los chunks modificados (test_actualizacion_incremental_del_indice), sin reentrenar nada."),
    "problema_de_formato_o_tono": (False,
        "Los errores observados son de calculo, no de formato: el modelo dio 11, 13, 20 y 22 pallets "
        "para la misma rampla (docs/limites_metrica.md) y flash-lite dio 660 y 576 cajas en vez de 666 "
        "(docs/decision-arquitectura.md). En la corrida real (trace-7d10b384) respondio en espanol, "
        "con el formato pedido y citando [n]."),
    "dataset_grande_y_de_calidad": (False,
        "Hay 25 casos con respuesta de referencia (src/precision.py) y 10 revisados a mano "
        "(docs/revision_manual.json): muy lejos de los cientos de ejemplos que pide un ajuste."),
    "presupuesto_limitado_o_iterar_rapido": (True,
        "Una consulta real cuesta USD 0.000863 y tarda 2.9 s. Cambiar un dato de la flota es "
        "editar el manual y reindexar un chunk, no repetir un entrenamiento."),
    "necesita_multiples_variantes": (False,
        "Un solo asistente para un solo centro de distribucion y un solo publico (planificacion "
        "de despacho y jefes de bodega)."),
}

# ---------- Metodo 2: matriz ponderada propia (puntaje 1 = malo, 5 = muy bueno)
CRITERIOS = [
    # (criterio, peso, {tecnica: puntaje}, justificacion)
    ("Actualizar datos de flota, productos y andenes", 0.25,
     {"RAG": 5, "Fine-tuning completo": 1, "PEFT": 2},
     "RAG reindexa solo lo modificado; FT y PEFT exigen reentrenar cada vez que entra un camion o un SKU."),
    ("Citar la fuente de cada dato (criterio no compensable)", 0.25,
     {"RAG": 5, "Fine-tuning completo": 1, "PEFT": 1},
     "Solo RAG sabe de que seccion del manual salio cada medida; un modelo ajustado no puede citar."),
    ("Datos disponibles para implementarla hoy", 0.20,
     {"RAG": 5, "Fine-tuning completo": 1, "PEFT": 2},
     "RAG necesita el manual (lo hay); FT/PEFT necesitan cientos de pares etiquetados (hay 25)."),
    ("Costo inicial y de mantencion", 0.15,
     {"RAG": 4, "Fine-tuning completo": 1, "PEFT": 3},
     "RAG paga embeddings y tokens de contexto; FT paga GPU, etiquetado y reentrenamientos."),
    ("Latencia por consulta", 0.10,
     {"RAG": 3, "Fine-tuning completo": 5, "PEFT": 4},
     "RAG suma ~1 s de recuperacion y un prompt mas largo; un modelo ajustado responde directo."),
    ("Exactitud de los calculos de capacidad", 0.05,
     {"RAG": 3, "Fine-tuning completo": 2, "PEFT": 2},
     "Ninguna tecnica garantiza aritmetica correcta: se resuelve con validacion en codigo "
     "(src/calculo_carga.py). RAG aporta ademas las medidas exactas como entrada."),
]


def matriz_ponderada():
    assert abs(sum(c[1] for c in CRITERIOS) - 1) < 1e-9, "los pesos deben sumar 1"
    return {t: round(sum(peso * pts[t] for _, peso, pts, _ in CRITERIOS), 2) for t in TECNICAS}


def generar_documento(puntos_reglas, puntos_matriz, ganadora):
    l = ["# Decision de personalizacion: asistente de asignacion de carga (Gate 2)", ""]
    l += ["> Alcance: este documento decide para el servicio RAG que asiste la asignacion de carga a "
          "camiones y ramplas (*Manual de Asignacion de Carga y Despacho v1.3*). La decision anterior "
          "([decision_personalizacion.md](decision_personalizacion.md), PEFT) corresponde al "
          "clasificador de errores del Modulo 1.", ""]
    l += ["## 1. El problema", "",
          "Planificacion de despacho necesita saber que carga cabe en cada vehiculo considerando el "
          "tamano interior del camion o rampla, su altura y capacidad de peso, las dimensiones y el "
          "peso de los productos y pallets, la regla de no apilar y la altura de los andenes. El modelo "
          "base no conoce la flota ni los productos del centro, y cuando calcula por su cuenta se "
          "equivoca: en las pruebas del proyecto entrego cifras distintas para la misma rampla y llamo "
          "\"optima validada\" a una cifra incorrecta (docs/limites_metrica.md).", ""]
    l += ["## 2. Metodo 1: las cinco preguntas", "", "| Pregunta | Respuesta | Evidencia |", "|---|---|---|"]
    for clave, (valor, evidencia) in RESPUESTAS.items():
        l.append(f"| `{clave}` | {'Si' if valor else 'No'} | {evidencia} |")
    l += ["", "Puntaje: " + ", ".join(f"**{t}: {p}**" for t, p in
                                     sorted(puntos_reglas.items(), key=lambda x: -x[1])), ""]
    l += ["## 3. Metodo 2: matriz ponderada de criterios propios", "",
          "| Criterio | Peso | RAG | Fine-tuning | PEFT | Por que |", "|---|---|---|---|---|---|"]
    for criterio, peso, pts, porque in CRITERIOS:
        l.append(f"| {criterio} | {peso:.2f} | {pts['RAG']} | {pts['Fine-tuning completo']} "
                 f"| {pts['PEFT']} | {porque} |")
    l.append(f"| **Total ponderado (sobre 5)** | 1.00 | **{puntos_matriz['RAG']}** | "
             f"**{puntos_matriz['Fine-tuning completo']}** | **{puntos_matriz['PEFT']}** | |")
    l += ["", "## 4. Tecnica elegida y por que", "",
          f"Elijo **{ganadora} + validacion deterministica en codigo**. Los dos metodos coinciden en RAG. "
          "Al modelo le falta *conocimiento* que cambia (flota, productos, andenes), no *comportamiento*; "
          "y sus errores de aritmetica no los corrige ninguna tecnica de personalizacion, sino un calculo "
          "en codigo que contrasta cada cifra antes de darla por buena.", "",
          "- **Contra fine-tuning completo:** hay 25 casos de referencia y no cientos; cada camion o SKU "
          "nuevo obligaria a reentrenar; y un modelo ajustado no puede citar la seccion del manual de la "
          "que salio una medida, lo que incumple un criterio no compensable.",
          "- **Contra PEFT:** es mas barato, pero resuelve formato y tono, que hoy no fallan. No aporta "
          "trazabilidad ni corrige los calculos.",
          "- **Costo que acepto con RAG:** prompt mas largo y ~1 s de recuperacion. Con USD 0.0009 por "
          "consulta es aceptable para la operacion de despacho.", ""]
    l += ["## 5. Evidencia de que la decision funciona", "",
          "- Recuperacion medida sobre el corpus propio (docs/metricas_recuperacion.json): con k=3, "
          "exhaustividad 1.00 en las 8 preguntas con respuesta; con k=2 baja a 0.94. Por eso el "
          "servicio usa k=3.",
          "- Corrida real trace-7d10b384: la respuesta cito 3 fragmentos y la validacion en codigo "
          "confirmo 22 pallets, 17600 kg, limitante geometria.",
          "- Debilidad observada en esa misma corrida: el modelo pidio la altura del pallet aunque el "
          "manual la define (100 mm), porque ese fragmento no quedo entre los 3 recuperados. Es una "
          "falla de recuperacion, no de personalizacion, y queda registrada en la matriz de riesgos.", ""]
    l += ["## 6. Que cambiaria la decision", "",
          "- Si al revisar 20 respuestas reales mas del 15 % (3 de 20) no cumple el formato pedido, "
          "combinaria **RAG + PEFT**: RAG aporta los datos y la cita, el adapter fija el formato.",
          "- Si el catalogo dejara de cambiar y se acumularan mas de 200 pares pregunta-respuesta "
          "revisados por jefes de bodega, reevaluaria PEFT para bajar la latencia.", ""]
    l += ["## 7. Que se necesita para ejecutarla", "",
          "Ya esta ejecutada: indice persistido en `indice_gate2/` (16 chunks, `gemini-embedding-001`), "
          "servicio en `src/servicio_rag.py` y calculo en `src/calculo_carga.py`. Cuando cambie la flota "
          "o un producto hay que actualizar **dos lugares**: `manual_asignacion_carga.txt` (lo que el RAG "
          "cita) y el catalogo de `src/calculo_carga.py` (lo que valida). La prueba "
          "`test_calculadora_reproduce_valores_de_referencia` y `src/metricas_recuperacion.py` avisan si "
          "quedan desalineados."]
    return "\n".join(l) + "\n"


def main():
    respuestas = {k: v for k, (v, _) in RESPUESTAS.items()}
    puntos_reglas = recomendar_estrategia(respuestas)
    puntos_matriz = matriz_ponderada()
    ganadora_reglas = max(puntos_reglas, key=puntos_reglas.get)
    ganadora_matriz = max(puntos_matriz, key=puntos_matriz.get)
    print("metodo 1 (cinco preguntas):", puntos_reglas)
    print("metodo 2 (matriz ponderada):", puntos_matriz)
    if ganadora_reglas != ganadora_matriz:
        raise SystemExit(f"Los metodos no coinciden ({ganadora_reglas} vs {ganadora_matriz}): "
                         "revisa la evidencia antes de decidir.")
    SALIDA.write_text(generar_documento(puntos_reglas, puntos_matriz, ganadora_reglas), encoding="utf-8")
    print(f"decision: {ganadora_reglas} -> {SALIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
