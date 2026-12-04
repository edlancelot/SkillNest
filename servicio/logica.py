"""Funcionalidad del asistente, sin nada de HTTP.

- responder: el flujo RAG del Gate 2 (src/servicio_rag.py), con citas y
  validacion de capacidad en codigo.
- ficha_vehiculo: datos de la flota y andenes compatibles (src/calculo_carga.py).

El flujo RAG se importa la primera vez que llega una consulta, no al importar
este modulo: asi el servicio arranca y muestra /docs sin clave de API.
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

SRC = Path(__file__).resolve().parent.parent / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from calculo_carga import VEHICULOS, andenes_compatibles  # noqa: E402

load_dotenv()

_rag = None


def flujo_rag():
    """Importa src/servicio_rag.py una sola vez, cuando se necesita."""
    global _rag
    if _rag is None:
        import servicio_rag

        _rag = servicio_rag
    return _rag


def modo_simulado():
    """Simulado si se pide con SERVICIO_SIMULADO=1 o si no hay clave de Gemini."""
    return os.getenv("SERVICIO_SIMULADO") == "1" or not os.getenv("GEMINI_API_KEY")


def responder(pregunta):
    resultado = flujo_rag().consultar(pregunta, simulado=modo_simulado())
    resultado.pop("auditoria", None)
    return resultado


def ficha_vehiculo(vehiculo_id):
    vehiculo = VEHICULOS.get(vehiculo_id)
    if vehiculo is None:
        return None
    return {
        "vehiculo_id": vehiculo_id,
        "nombre": vehiculo["nombre"],
        "capacidad_kg": vehiculo["capacidad_kg"],
        "interior_mm": {k: vehiculo[k] for k in ("largo", "ancho", "alto")},
        "andenes_compatibles": andenes_compatibles(vehiculo_id),
    }
