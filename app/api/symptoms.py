"""Symptom log routes. Handlers only translate HTTP <-> service calls."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, status
from sqlalchemy.orm import Session

from app import services
from app.constants import MAX_PATIENT_ID_LENGTH, PATIENT_ID_PATTERN
from app.database import get_db
from app.schemas import (
    ErrorResponse,
    SortOrder,
    SymptomHistory,
    SymptomLogCreate,
    SymptomLogRead,
    SymptomSummary,
)

router = APIRouter(prefix="/api", tags=["symptoms"])

DbSession = Annotated[Session, Depends(get_db)]
PatientIdPath = Annotated[
    str,
    Path(
        min_length=1,
        max_length=MAX_PATIENT_ID_LENGTH,
        pattern=PATIENT_ID_PATTERN,
        description="Patient identifier (letters, numbers, '-' or '_').",
        examples=["patient-001"],
    ),
]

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


@router.get(
    "/patients/{patient_id}/symptoms",
    response_model=SymptomHistory,
    responses=VALIDATION_ERROR_RESPONSE,
    summary="List a patient's symptom history",
    description=(
        "Returns every symptom log for the patient sorted by when it occurred. "
        "An unknown patient returns an empty list: there is no patient registry in "
        "scope, and 'no history yet' is a valid state rather than an error."
    ),
)
def list_patient_symptoms(
    patient_id: PatientIdPath,
    db: DbSession,
    order: Annotated[
        SortOrder, Query(description="'asc' = oldest first (default), 'desc' = newest first.")
    ] = "asc",
) -> SymptomHistory:
    return services.get_patient_history(db, patient_id, order)


@router.get(
    "/patients/{patient_id}/summary",
    response_model=SymptomSummary,
    responses=VALIDATION_ERROR_RESPONSE,
    summary="Summarise a patient's symptoms for providers",
)
def get_patient_summary(patient_id: PatientIdPath, db: DbSession) -> SymptomSummary:
    return services.get_patient_summary(db, patient_id)
