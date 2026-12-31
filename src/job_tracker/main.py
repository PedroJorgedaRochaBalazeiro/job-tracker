import logging
from typing import Annotated

from fastapi import Depends, FastAPI, Response, status
from pydantic import BaseModel
from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError

from job_tracker.applications import router as applications_router
from job_tracker.db import get_engine

logger = logging.getLogger(__name__)

app = FastAPI(title="job-tracker", version="0.1.0")
app.include_router(applications_router)


class Health(BaseModel):
    status: str
    database: str


@app.get("/health", responses={503: {"model": Health}}, tags=["sistema"])
def health(response: Response, engine: Annotated[Engine, Depends(get_engine)]) -> Health:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        logger.exception("A base de dados não respondeu")
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return Health(status="degraded", database="unavailable")
    return Health(status="ok", database="ok")
