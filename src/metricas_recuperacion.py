import argparse
import json
import sys
from datetime import date
from statistics import mean

import servicio_rag as sr
from evaluador_rag import f1_score, precision_at_k, recall_at_k

# Ground truth: chunks que un lector humano necesita para responder cada pregunta.
# Los ids son estables (derivan del contenido): si el manual cambia, el script lo detecta.
P = "manual_asignacion_carga-"
CASOS = [
    {"pregunta": "¿Cuáles son las medidas interiores y la capacidad máxima de la rampla R15?",
     "relevantes": {P + "s1-c183f3c4d119"}},
    {"pregunta": "¿Cuántas cajas P-400 caben en el camión C6 y qué factor limita la carga?",
     "relevantes": {P + "s4-a5db1779c15e"}},
    {"pregunta": "¿Cuántos pallets caben en la rampla R15 sin apilar y cuánta holgura queda bajo el techo?",
     "relevantes": {P + "s4-a5db1779c15e", P + "s4-b8ba534cad65"}},
    {"pregunta": "¿Qué debo hacer si no conozco la altura del pallet?",
     "relevantes": {P + "s2-59485fd7f3b7"}},
    {"pregunta": "¿Cuánto pesa un pallet cargado con producto P-2494 y cuánto pesa una caja P-400?",
     "relevantes": {P + "s2-103133baa245"}},
    {"pregunta": "¿Se pueden apilar pallets dentro de la rampla?",
     "relevantes": {P + "s3-87ce7509e433"}},
    {"pregunta": "¿En qué andenes puede cargar el camión rígido C6?",
     "relevantes": {P + "s6-0e6e89bf5e7a", P + "s6-a915561b47a7"}},
    {"pregunta": "¿Qué vehículo se asigna a una carga grande de más de 5 m3?",
     "relevantes": {P + "s5-f8af1a0fc8d3", P + "s5-8b82d30ee5d9"}},
    # Pregunta sin respuesta en el corpus: recall no aplica; sirve para ver la distancia
    {"pregunta": "¿Cuál es el costo del flete por kilómetro de la rampla R15?",
     "relevantes": set()},
]
KS = [1, 2, 3]
SALIDA_JSON = sr.RAIZ / "docs" / "metricas_recuperacion.json"
SALIDA_TXT = sr.RAIZ / "resultados_evaluacion_rag.txt"


def validar_ground_truth(ids_indice: set[str]):
    faltantes = {i for c in CASOS for i in c["relevantes"]} - ids_indice
    if faltantes:
        sys.exit(f"El ground truth apunta a chunks que ya no existen en el indice: {sorted(faltantes)}.\n"
                 "El manual cambio: vuelve a revisar los chunks y actualiza CASOS.")


def evaluar(vectorstore) -> list[dict]:
    resultados = []
    for caso in CASOS:
        pares = vectorstore.similarity_search_with_score(caso["pregunta"], k=max(KS))
        ids = [d.metadata["chunk_id"] for d, _ in pares]
        fila = {"pregunta": caso["pregunta"], "relevantes": sorted(caso["relevantes"]),
                "recuperados": ids, "distancias": [round(s, 4) for _, s in pares], "por_k": {}}
        for k in KS:
            p = precision_at_k(ids[:k], caso["relevantes"])
            r = recall_at_k(ids[:k], caso["relevantes"])
            fila["por_k"][k] = {"precision": round(p, 3), "recall": None if r is None else round(r, 3),
                                "f1": round(f1_score(p, r), 3)}
        resultados.append(fila)
    return resultados


def resumir(resultados: list[dict]) -> dict:
    con_respuesta = [r for r in resultados if r["relevantes"]]
    resumen = {}
    for k in KS:
        resumen[k] = {m: round(mean(r["por_k"][k][m] for r in con_respuesta), 3)
                      for m in ("precision", "recall", "f1")}
        # Techo de precision: con 1 chunk relevante y k=3, lo maximo posible es 0.33
        resumen[k]["precision_maxima_posible"] = round(
            mean(min(len(r["relevantes"]), k) / k for r in con_respuesta), 3)
    return resumen


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--simulado", action="store_true")
    args = parser.parse_args()

    vectorstore = sr.cargar_indice(args.simulado, [])
    validar_ground_truth(set(vectorstore.get()["ids"]))
    resultados = evaluar(vectorstore)
    resumen = resumir(resultados)

    modo = "simulado (sin valor como metrica)" if args.simulado else f"real ({sr.MODELO_EMBEDDINGS})"
    config = f"chunk_size={sr.CHUNK_SIZE}, chunk_overlap={sr.CHUNK_OVERLAP}, chunks={len(vectorstore.get()['ids'])}"
    reporte = {"fecha": str(date.today()), "modo": modo, "configuracion": config,
               "resumen_por_k": resumen, "casos": resultados}
    SALIDA_JSON.write_text(json.dumps(reporte, ensure_ascii=False, indent=2), encoding="utf-8")

    lineas = [f"Fecha: {date.today()}", f"Modo: {modo}", f"Configuracion: {config}", ""]
    for k in KS:
        s = resumen[k]
        lineas.append(f"k={k} | P={s['precision']:.2f} (max posible {s['precision_maxima_posible']:.2f}) "
                      f"| R={s['recall']:.2f} | F1={s['f1']:.2f}")
    lineas.append("")
    for r in resultados:
        m = r["por_k"][3]
        rec = "n/a" if m["recall"] is None else f"{m['recall']:.2f}"
        lineas.append(f"k=3 P={m['precision']:.2f} R={rec} F1={m['f1']:.2f} "
                      f"dist_min={r['distancias'][0]:.3f} | {r['pregunta']}")
    texto = "\n".join(lineas)
    SALIDA_TXT.write_text(texto + "\n", encoding="utf-8")
    print(texto)
    print(f"\nGuardado en {SALIDA_JSON.relative_to(sr.RAIZ)} y {SALIDA_TXT.relative_to(sr.RAIZ)}")


if __name__ == "__main__":
    main()
