from enum import Enum
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from decimal import Decimal
from datetime import date, datetime


# Pesos del dígito verificador del CUIT (módulo 11).
# Fuente externa (no está en el material): algoritmo público del CUIT de ARCA (ex AFIP).
PESOS_CUIT = [5, 4, 3, 2, 7, 6, 5, 4, 3, 2]

# Por debajo de esta confianza, el gasto pasa a revisión humana (D11).
UMBRAL_CONFIANZA = 0.6


def cuit_es_valido(cuit: str) -> bool:
    """Devuelve True si el último dígito del CUIT coincide con el verificador calculado."""
    suma = 0
    for posicion in range(10):
        suma = suma + int(cuit[posicion]) * PESOS_CUIT[posicion]
    resto = suma % 11
    if resto == 0:
        verificador = 0
    elif resto == 1:
        return False  # daría 10: no es un CUIT posible
    else:
        verificador = 11 - resto
    return verificador == int(cuit[10])


class Categoria(str, Enum):
    servicio = "servicio"
    producto = "producto"
    abono = "abono"
    otra = "otra"

class Tipo(str, Enum):
    factura_a = "factura_a"
    factura_b = "factura_b"
    factura_c = "factura_c"
    ticket = "ticket"
    recibo = "recibo"    

class Observacion(str, Enum):
    duplicado = "duplicado"                              # Python: misma factura ya aprobada
    duplicado_periodico = "duplicado_periodico"          # Python: mismo CUIT + abono + período
    datos_incompletos = "datos_incompletos"              # LLM: falta fecha, CUIT o período
    supera_limite = "supera_limite"                      # Python: importe > límite del consorcio
    no_corresponde_consorcio = "no_corresponde_consorcio"  # Python + LLM
    sin_respaldo = "sin_respaldo"                        # LLM
    no_es_factura = "no_es_factura"                      # LLM: la pieza no es un comprobante
    es_ticket = "es_ticket"                              # Python: comprobante no fiscal (caja chica)

class Canal(str, Enum):
    mail = "mail"
    whatsapp = "whatsapp"
    otro = "otro"    

class Cabecera(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fecha: date | None = None                       # puede faltar → datos_incompletos
    cuit: str | None = Field(default=None, pattern=r"^\d{11}$")  # puede faltar → datos_incompletos
    tipo: Tipo
    numero: str = Field(pattern=r"^\d{4}-\d{8}$")
    importe_total: Decimal = Field(gt=0)
    proveedor: str = Field(min_length=5)
    periodo: str | None = Field(default=None, pattern=r"^(0[1-9]|1[0-2])-\d{4}$")

    # Corre después del pattern: acá el CUIT ya tiene 11 dígitos.
    @field_validator("cuit")
    @classmethod
    def validar_cuit(cls, valor: str | None) -> str | None:
        if valor is None:
            return valor  # si falta, lo controla la regla de completitud de Salida
        if not cuit_es_valido(valor):
            raise ValueError("el dígito verificador del CUIT no es válido")
        return valor

    # Corre ANTES de que Pydantic convierta: recibe "DD/MM/AAAA" y devuelve un date.
    @field_validator("fecha", mode="before")
    @classmethod
    def leer_fecha_argentina(cls, valor):
        if valor is None:
            return None  # si falta, lo controla validar_completitud
        return datetime.strptime(valor, "%d/%m/%Y").date()

class Detalle(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cantidad: int = Field(gt=0)
    descripcion: str = Field(min_length=5)
    costo_unitario: Decimal = Field(gt=0)



class Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid")

    consorcio_id: str = Field(pattern=r"^CONS-\d{4}$")
    periodo_revision: str = Field(pattern=r"^(0[1-9]|1[0-2])-\d{4}$")
    canal: Canal
    texto_pieza: str = Field(min_length=1)

class Salida(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cabecera: Cabecera | None = None   # vacía solo si la pieza no es una factura
    items: list[Detalle] = []          # al menos 1 si es factura (lo controla validar_completitud)
    categoria: Categoria
    observaciones: list[Observacion] = []
    motivo: str = Field(min_length=10)
    requiere_humano: bool
    confianza: float = Field(ge=0, le=1)

    # Qué tiene que venir según el caso: una factura necesita cabecera e ítems;
    # si le faltan datos clave, tiene que estar marcada como datos_incompletos.
    @model_validator(mode="after")
    def validar_completitud(self) -> "Salida":
        if Observacion.no_es_factura in self.observaciones:
            return self  # no es un comprobante: no se le piden datos de factura
        if self.cabecera is None:
            raise ValueError("si la pieza es una factura, la cabecera es obligatoria")
        if len(self.items) == 0:
            raise ValueError("si la pieza es una factura, tiene que tener al menos 1 ítem")
        falta_fecha_o_cuit = self.cabecera.fecha is None or self.cabecera.cuit is None
        abono_sin_periodo = self.categoria == Categoria.abono and self.cabecera.periodo is None
        if (falta_fecha_o_cuit or abono_sin_periodo) and Observacion.datos_incompletos not in self.observaciones:
            raise ValueError(
                "si falta la fecha o el CUIT, o es un abono sin período, "
                "observaciones tiene que incluir 'datos_incompletos'"
            )
        return self

    # Compara ítems contra el total (solo si es una factura con cabecera).
    @model_validator(mode="after")
    def validar_total(self) -> "Salida":
        if self.cabecera is None:
            return self
        suma = Decimal("0")
        for item in self.items:
            suma = suma + item.cantidad * item.costo_unitario
        if round(suma, 2) != round(self.cabecera.importe_total, 2):
            raise ValueError(
                f"la suma de los ítems ({round(suma, 2)}) no coincide "
                f"con el importe total ({self.cabecera.importe_total})"
            )
        return self

    # Regla de revisión humana (D11): si hay algo para revisar, requiere_humano tiene que ser True.
    @model_validator(mode="after")
    def validar_revision_humana(self) -> "Salida":
        hay_observaciones = len(self.observaciones) > 0
        es_otra = self.categoria == Categoria.otra
        confianza_baja = self.confianza < UMBRAL_CONFIANZA
        if (hay_observaciones or es_otra or confianza_baja) and not self.requiere_humano:
            raise ValueError(
                "requiere_humano debe ser true si hay observaciones, "
                f"la categoría es 'otra' o la confianza es menor a {UMBRAL_CONFIANZA}"
            )
        return self
