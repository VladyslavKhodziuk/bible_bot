from pydantic import BaseModel


class ErrorOut(BaseModel):
    error: str
    detail: str | None = None
