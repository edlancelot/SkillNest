"""Capa HTTP del asistente de asignacion de carga.

Arranque, desde la raiz del repositorio:
    uvicorn servicio.main:app --reload
"""

from typing import Annotated

from fastapi import FastAPI, HTTPException, Path

from servicio import logica
from servicio.errores import registrar
from servicio.esquemas import Consulta, ErrorRespuesta, FichaVehiculo, Respuesta

app = FastAPI(
    title="Asistente de asignacion de carga",
    version="0.2.0",
    description=(
        "Responde preguntas sobre la asignacion de carga a camiones y ramplas "
        "con el manual de despacho, cita sus fuentes y valida en codigo las "
        "capacidades antes de darlas por buenas."
    ),
)
registrar(app)

ERROR_404 = {"model": ErrorRespuesta, "description": "El recurso no existe."}
ERROR_422 = {"model": ErrorRespuesta, "description": "Entrada invalida."}


@app.get("/salud", tags=["sistema"], summary="Comprobar el servicio")
def salud():
    """Responde si el servicio esta en marcha. No usa el modelo."""
    return {"estado": "ok"}


@app.post(
    "/consultas",
    response_model=Respuesta,
    tags=["consultas"],
    summary="Consultar el manual de asignacion de carga",
    responses={422: ERROR_422},
)
def consultar(consulta: Consulta):
    """Devuelve la respuesta con sus fuentes y, si la pregunta pide una
    cantidad, la validacion de capacidad calculada en codigo.

    Si el manual no cubre la pregunta, la respuesta lo dice y la lista de
    fuentes va vacia. Si la cifra generada no coincide con el calculo, la
    asignacion queda retenida para revision humana.
    """
    return Respuesta(**logica.responder(consulta.pregunta))


@app.get(
    "/vehiculos/{vehiculo_id}",
    response_model=FichaVehiculo,
    tags=["flota"],
    summary="Consultar un vehiculo y sus andenes compatibles",
    responses={404: ERROR_404, 422: ERROR_422},
)
def consultar_vehiculo(
    vehiculo_id: Annotated[
        str,
        Path(
            pattern=r"^[A-Z]\d{1,3}$",
            description="Identificador del vehiculo: una letra mayuscula y de 1 a 3 digitos.",
            examples=["R15"],
        ),
    ],
):
    """Devuelve capacidad, medidas interiores y andenes compatibles."""
    ficha = logica.ficha_vehiculo(vehiculo_id)
    if ficha is None:
        raise HTTPException(404, f"No existe el vehiculo {vehiculo_id}.")
    return FichaVehiculo(**ficha)
