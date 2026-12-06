"""Symptom log routes. Handlers only translate HTTP <-> service calls."""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app import services
from app.database import get_db
from app.schemas import ErrorResponse, SymptomLogCreate, SymptomLogRead

router = APIRouter(prefix="/api", tags=["symptoms"])

DbSession = Annotated[Session, Depends(get_db)]

VALIDATION_ERROR_RESPONSE = {422: {"model": ErrorResponse, "description": "Validation error"}}


@router.post(
    "/symptoms",
    status_code=status.HTTP_201_CREATED,
    response_model=SymptomLogRead,
    responses=VALIDATION_ERROR_RESPONSE,
    summary="Log a new symptom",
)
def create_symptom(payload: SymptomLogCreate, db: DbSession) -> SymptomLogRead:
    log = services.create_symptom_log(db, payload)
    return SymptomLogRead.model_validate(log)
