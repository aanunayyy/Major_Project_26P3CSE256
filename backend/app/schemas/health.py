from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    environment: str
    database: str
    version: str
    message: str
