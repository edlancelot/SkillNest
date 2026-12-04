"""Verifica el servicio contra los criterios de aceptacion de la ficha.

Uso, desde la raiz del repositorio:
    python verificar_servicio.py          # modo simulado: sin API ni costo
    python verificar_servicio.py --real   # usa Gemini (requiere GEMINI_API_KEY)

En modo simulado, CA-04 fija la respuesta del modelo al texto de "sin
informacion" para comprobar como la trata el servicio. CA-07 siempre fija
la respuesta del modelo a una cifra erronea, como dice la ficha.
"""

import logging
import os
import sys
from contextlib import contextmanager

REAL = "--real" in sys.argv
if not REAL:
    os.environ["SERVICIO_SIMULADO"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from servicio import logica  # noqa: E402
from servicio.main import app  # noqa: E402

cliente = TestClient(app)
MANUAL = "manual_asignacion_carga.txt"
P_C6_CAJAS = "¿Cuántas cajas P-400 caben en el camión C6?"
P_R15_PALLETS = "¿Cuántos pallets P-2494 caben en la rampla R15?"
P_C6_PALLETS = "¿Cuántos pallets P-2494 caben en el camión C6?"
P_FUERA = "¿Cuál es el precio del combustible diésel?"


def esquema():
    return cliente.get("/openapi.json").json()


def consultar(pregunta):
    return cliente.post("/consultas", json={"pregunta": pregunta})


@contextmanager
def modelo_responde(texto):
    """Fija lo que devuelve el modelo, sin tocar el resto del flujo."""
    rag = logica.flujo_rag()
    original = rag.generar
    rag.generar = lambda mensajes, limpios, simulado: (texto, 0, 0, "fijado_en_prueba")
    try:
        yield
    finally:
        rag.generar = original


def docs_navegables():
    r = cliente.get("/docs")
    if r.status_code != 200:
        return False, f"/docs responde {r.status_code}"
    return True, f"rutas documentadas: {sorted(esquema()['paths'])}"


def campos_documentados():
    esquemas = esquema()["components"]["schemas"]
    sin = [
        f"{nombre}.{campo}"
        for nombre in ("Consulta", "Respuesta", "Fuente", "Validacion", "FichaVehiculo")
        for campo, datos in esquemas[nombre]["properties"].items()
        if "description" not in datos
    ]
    if sin:
        return False, f"sin descripcion: {sin}"
    return True, "todos los campos tienen descripcion"


def ca_01():
    r = consultar(P_C6_CAJAS)
    campos = set(r.json())
    ok = r.status_code == 200 and {"respuesta", "fuentes", "requiere_revision_humana"} <= campos
    return ok, f"estado {r.status_code}, campos {sorted(campos)}"


def ca_02():
    r = cliente.post("/consultas", json={"pregunta": ""})
    datos = r.json()
    ok = (
        r.status_code == 422
        and datos.get("codigo") == "entrada_invalida"
        and "validacion" not in datos
    )
    return ok, f"estado {r.status_code}, codigo {datos.get('codigo')}, campos {datos.get('campos')}"


def ca_03():
    fuentes = consultar(P_C6_CAJAS).json()["fuentes"]
    completas = [
        f for f in fuentes if f["fuente"] == MANUAL and f["seccion"] and f["chunk_id"]
    ]
    return bool(completas), f"primera fuente: {fuentes[0] if fuentes else 'ninguna'}"


def ca_04():
    if REAL:
        datos = consultar(P_FUERA).json()
    else:
        with modelo_responde(logica.flujo_rag().SIN_CONTEXTO):
            datos = consultar(P_FUERA).json()
    ok = datos["fuentes"] == [] and datos["respuesta"].startswith("No tengo informacion")
    return ok, f"fuentes: {datos['fuentes']}, respuesta: {datos['respuesta'][:45]}..."


def ca_05():
    v = consultar(P_R15_PALLETS).json()["validacion"]
    ok = v["maximo_unidades"] == 22 and v["limitante"] == "geometria"
    return ok, f"{v['maximo_unidades']} unidades, limitante {v['limitante']}"


def ca_06():
    v = consultar(P_C6_PALLETS).json()["validacion"]
    ok = v["maximo_unidades"] == 0 and v["limitante"] == "altura"
    return ok, f"{v['maximo_unidades']} unidades, limitante {v['limitante']}"


def ca_07():
    with modelo_responde("En la rampla R15 caben 20 pallets P-2494 [1]."):
        datos = consultar(P_R15_PALLETS).json()
    retenida = "retenida para revision humana" in datos["respuesta"].lower()
    ok = datos["requiere_revision_humana"] is True and retenida
    return ok, (
        f"requiere_revision_humana={datos['requiere_revision_humana']}, "
        f"coincide={datos['validacion']['coincide']} "
        f"(modelo 20, calculado {datos['validacion']['maximo_unidades']})"
    )


def ca_09():
    esperados = {P_C6_CAJAS: 666, P_R15_PALLETS: 22, P_C6_PALLETS: 0}
    obtenidos = {
        p: consultar(p).json()["validacion"]["maximo_unidades"] for p in esperados
    }
    aciertos = sum(obtenidos[p] == n for p, n in esperados.items())
    return aciertos == 3, f"{aciertos} de 3 coinciden: {list(obtenidos.values())}"


COMPROBACIONES = [
    ("DOC-1", "documentacion en /docs", docs_navegables),
    ("DOC-2", "campos documentados", campos_documentados),
    ("CA-01", "(RF-01) JSON con respuesta, fuentes y revision", ca_01),
    ("CA-02", "(RF-01) pregunta vacia: error JSON sin cifras", ca_02),
    ("CA-03", "(RF-02) fuente con archivo, seccion y chunk_id", ca_03),
    ("CA-04", "(RF-02) fuera del manual: no inventa", ca_04),
    ("CA-05", "(RF-03) R15 con P-2494: 22 por geometria", ca_05),
    ("CA-06", "(RF-03) C6 con P-2494: 0 por altura", ca_06),
    ("CA-07", "(RF-03) cifra erronea: retenida", ca_07),
    ("CA-09", "(RNF-02) 3 casos de referencia", ca_09),
]


def silenciar_consola():
    """Los eventos del flujo RAG siguen yendo al archivo de logs, no a la pantalla."""
    rag = logica.flujo_rag()
    rag.logger.handlers = [
        h for h in rag.logger.handlers if isinstance(h, logging.FileHandler)
    ]


def ejecutar(comprobaciones):
    silenciar_consola()
    print(f"Modo: {'real (Gemini)' if REAL else 'simulado (sin API)'}\n")
    cumplidas = 0
    for id_, descripcion, prueba in comprobaciones:
        try:
            ok, evidencia = prueba()
        except Exception as error:
            ok = False
            evidencia = f"error: {type(error).__name__}({error})"
        estado = "PASA " if ok else "FALLA"
        print(f"{estado} {id_} {descripcion} -> {evidencia}")
        cumplidas += 1 if ok else 0
    print(
        f"\n{cumplidas} de {len(comprobaciones)} comprobaciones cumplidas"
    )
    return cumplidas == len(comprobaciones)


if __name__ == "__main__":
    raise SystemExit(0 if ejecutar(COMPROBACIONES) else 1)
