"""Permisos: de un usuario a lo que puede leer."""
from pydantic import BaseModel, ConfigDict, Field, model_validator

from rag.config import CONFIG_RAG
from rag.ingesta import Rol


class Usuario(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rol: Rol
    consorcio_id: str | None = Field(default=None, pattern=r"^CONS-\d{4}$")

    @model_validator(mode="after")
    def validar_consorcio(self) -> "Usuario":
        if self.rol == Rol.consejo and self.consorcio_id is None:
            raise ValueError("un usuario del Consejo tiene que pertenecer a un consorcio")
        return self


def obtener_usuario(nombre: str) -> Usuario:
    if nombre not in CONFIG_RAG["usuarios"]:
        raise PermissionError(f"usuario desconocido: {nombre}")  # sin usuario no hay búsqueda
    return Usuario.model_validate(CONFIG_RAG["usuarios"][nombre])


def armar_filtro(usuario: Usuario) -> dict:
    """Arma el where de ChromaDB. Funciona como el WHERE de una consulta SQL."""
    if usuario.rol == Rol.administracion:
        return {"rol_administracion": True}
    return {"$and": [
        {f"rol_{usuario.rol.value}": True},
        {"consorcio_id": usuario.consorcio_id},
    ]}