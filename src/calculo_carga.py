import re
from itertools import permutations

VEHICULOS = {
    "C6": {"nombre": "camion rigido C6", "largo": 6000, "ancho": 2400, "alto": 2400,
           "capacidad_kg": 8000, "altura_piso": 1000},
    "R15": {"nombre": "rampla R15", "largo": 15685, "ancho": 2507, "alto": 2599,
            "capacidad_kg": 25000, "altura_piso": 1200},
}
CARGAS = {
    "P-400": {"tipo": "caja", "largo": 400, "ancho": 300, "alto": 250, "peso_kg": 12},
    "P-2494": {"tipo": "pallet", "largo": 1400, "ancho": 1200, "alto_pallet": 100,
               "alto_producto": 2494, "peso_kg": 800},
}
ANDENES = {"Anden 1": 1000, "Anden 2": 1200, "Anden 3": 1100}
TOLERANCIA_ANDEN_MM = 100


def _geometria_cajas(v: dict, c: dict) -> tuple[int, str]:
    """Las cajas rotan en sus 3 ejes: se prueba cada orientacion y se queda la mejor."""
    mejor, detalle = 0, ""
    for l, a, h in permutations((c["largo"], c["ancho"], c["alto"])):
        n = (v["largo"] // l) * (v["ancho"] // a) * (v["alto"] // h)
        if n > mejor:
            mejor, detalle = n, f"orientacion {l}x{a}x{h} mm"
    return mejor, detalle


def _geometria_pallets(v: dict, c: dict, apilar: bool) -> tuple[int, str]:
    """Los pallets van en el piso y solo giran en el plano horizontal."""
    alto_total = c["alto_pallet"] + c["alto_producto"]
    if alto_total > v["alto"]:
        return 0, f"altura total {alto_total} mm supera el alto interior de {v['alto']} mm"
    niveles = v["alto"] // alto_total if apilar else 1
    opciones = []
    for a_lo_largo, a_lo_ancho in ((c["largo"], c["ancho"]), (c["ancho"], c["largo"])):
        filas, por_fila = v["largo"] // a_lo_largo, v["ancho"] // a_lo_ancho
        opciones.append((filas * por_fila * niveles,
                         f"{filas} filas de {por_fila} con {a_lo_largo} mm a lo largo, "
                         f"{niveles} nivel(es), altura total {alto_total} mm"))
    return max(opciones)


def capacidad(vehiculo_id: str, carga_id: str, apilar: bool = False) -> dict:
    """Capacidad = minimo entre limite geometrico y limite por peso (manual, seccion 4)."""
    v, c = VEHICULOS[vehiculo_id], CARGAS[carga_id]
    if c["tipo"] == "caja":
        geometrico, detalle = _geometria_cajas(v, c)
    else:
        geometrico, detalle = _geometria_pallets(v, c, apilar)
    por_peso = v["capacidad_kg"] // c["peso_kg"]
    maximo = min(geometrico, por_peso)
    if geometrico == 0:
        limitante = "altura"
    elif por_peso < geometrico:
        limitante = "peso"
    else:
        limitante = "geometria"
    return {"vehiculo": vehiculo_id, "carga": carga_id, "limite_geometrico": geometrico,
            "limite_peso": por_peso, "maximo_unidades": maximo,
            "peso_total_kg": maximo * c["peso_kg"], "limitante": limitante, "detalle": detalle}


def validar_asignacion(vehiculo_id: str, carga_id: str, unidades: int) -> dict:
    """Valida una asignacion concreta antes de despachar (manual, seccion 7)."""
    cap = capacidad(vehiculo_id, carga_id)
    peso = unidades * CARGAS[carga_id]["peso_kg"]
    return {"unidades": unidades, "peso_total_kg": peso,
            "excede_peso": peso > VEHICULOS[vehiculo_id]["capacidad_kg"],
            "excede_geometria": unidades > cap["limite_geometrico"],
            "valida": unidades <= cap["maximo_unidades"]}


def andenes_compatibles(vehiculo_id: str) -> list[str]:
    piso = VEHICULOS[vehiculo_id]["altura_piso"]
    return [a for a, h in ANDENES.items() if abs(h - piso) <= TOLERANCIA_ANDEN_MM]


# ---------- Validacion de la respuesta del modelo
_PIDE_CANTIDAD = re.compile(r"cu[aá]nt[oa]s|caben?|capacidad|m[aá]ximo", re.I)


def detectar_caso(pregunta: str) -> dict | None:
    """Identifica vehiculo y carga en una pregunta de cantidad. None si no es verificable."""
    t = pregunta.lower()
    if not _PIDE_CANTIDAD.search(t):
        return None
    carga = "P-2494" if re.search(r"pallet|p-?2494", t) else "P-400" if re.search(r"caja|p-?400", t) else None
    if re.search(r"rampla|r15|semirremolque", t):
        vehiculo = "R15"
    elif re.search(r"\bc6\b|r[ií]gido|cami[oó]n de 6", t):
        vehiculo = "C6"
    else:
        vehiculo = "R15" if carga == "P-2494" else None  # regla del manual, seccion 5
    if not (carga and vehiculo):
        return None
    apilar = bool(re.search(r"autoriz\w* (a )?apilar|apilar autorizado", t))
    return {"vehiculo": vehiculo, "carga": carga, "apilar": apilar}


def extraer_cifras(texto: str) -> list[int]:
    """Cantidades que el modelo afirma: '22 pallets', '666 cajas', '1.152 unidades'."""
    return [int(re.sub(r"[.,]", "", n))
            for n in re.findall(r"(\d{1,3}(?:[.,]\d{3})+|\d+)\s*(?:pallets?|cajas?|unidades)", texto, re.I)]


def validar_respuesta(pregunta: str, respuesta: str) -> dict | None:
    """Contrasta la cifra del modelo con el calculo. None si la pregunta no pide una cantidad verificable."""
    caso = detectar_caso(pregunta)
    if caso is None:
        return None
    cap = capacidad(caso["vehiculo"], caso["carga"], caso["apilar"])
    cifras = extraer_cifras(respuesta)
    return {**cap, "cifras_modelo": cifras, "coincide": cap["maximo_unidades"] in cifras}


if __name__ == "__main__":
    for v, c in (("C6", "P-400"), ("R15", "P-2494"), ("C6", "P-2494"), ("R15", "P-400")):
        print(capacidad(v, c))
    print("andenes C6:", andenes_compatibles("C6"), "| andenes R15:", andenes_compatibles("R15"))
