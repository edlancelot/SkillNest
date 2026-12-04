"""Contrato del servicio: lo que entra y lo que sale de cada endpoint."""

from pydantic import BaseModel, ConfigDict, Field


class Consulta(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    pregunta: str = Field(
        min_length=3,
        max_length=500,
        description=(
            "Pregunta sobre asignacion de carga, entre 3 y 500 caracteres "
            "(los espacios al inicio y al final se recortan)."
        ),
        examples=["¿Cuántos pallets P-2494 caben en la rampla R15?"],
    )


class Fuente(BaseModel):
    n: int = Field(description="Numero de la cita [n] dentro de la respuesta.")
    fuente: str = Field(description="Archivo del manual que respalda la cita.")
    seccion: str = Field(description="Seccion del manual de donde sale el fragmento.")
    chunk_id: str = Field(description="Identificador del fragmento en el indice.")


class Validacion(BaseModel):
    vehiculo: str = Field(description="Vehiculo detectado en la pregunta (C6 o R15).")
    carga: str = Field(description="Producto o pallet detectado (P-400 o P-2494).")
    maximo_unidades: int = Field(description="Maximo de unidades calculado en codigo.")
    peso_total_kg: int = Field(description="Peso total de ese maximo, en kg.")
    limitante: str = Field(description="Factor que limita: peso, geometria o altura.")
    coincide: bool = Field(
        description="Si la cifra de la respuesta generada coincide con el calculo."
    )


class Respuesta(BaseModel):
    respuesta: str = Field(description="Texto de la respuesta, con sus citas [n].")
    fuentes: list[Fuente] = Field(
        description="Fragmentos del manual que respaldan la respuesta; vacia si no hay."
    )
    requiere_revision_humana: bool = Field(
        description="True si la asignacion queda retenida para revision de una persona."
    )
    validacion: Validacion | None = Field(
        default=None,
        description="Calculo de capacidad en codigo; null si la pregunta no pide una cantidad.",
    )
    modo: str = Field(description="'real' (Gemini) o 'simulado' (sin API).")


class FichaVehiculo(BaseModel):
    vehiculo_id: str = Field(description="Identificador del vehiculo.")
    nombre: str = Field(description="Nombre del vehiculo en la flota.")
    capacidad_kg: int = Field(description="Peso maximo de carga, en kg.")
    interior_mm: dict[str, int] = Field(
        description="Medidas interiores (largo, ancho, alto), en mm."
    )
    andenes_compatibles: list[str] = Field(
        description="Andenes cuya altura calza con el piso de carga del vehiculo."
    )


class CampoInvalido(BaseModel):
    campo: str = Field(description="Campo que no cumple la regla.")
    problema: str = Field(description="Que regla incumple.")


class ErrorRespuesta(BaseModel):
    codigo: str = Field(description="Codigo estable del error.")
    mensaje: str = Field(description="Explicacion legible del error.")
    campos: list[CampoInvalido] | None = Field(
        default=None, description="Detalle por campo, si aplica."
    )
