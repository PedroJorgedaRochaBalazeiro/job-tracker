from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from job_tracker.db import SessionDep
from job_tracker.models import TRANSITIONS, Application, ApplicationStatus, StatusChange
from job_tracker.schemas import (
    ApplicationCreate,
    ApplicationPage,
    ApplicationRead,
    ApplicationUpdate,
    StatusChangeRead,
    StatusUpdate,
)

MAX_INT = 2**31 - 1

router = APIRouter(prefix="/applications", tags=["candidaturas"])

ApplicationId = Annotated[int, Path(ge=1, le=MAX_INT)]


def _get(session: Session, application_id: int, *, lock: bool = False) -> Application:
    application = session.get(Application, application_id, with_for_update=lock)
    if application is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Candidatura não encontrada.")
    return application


@router.post("", status_code=status.HTTP_201_CREATED, response_model=ApplicationRead)
def create_application(data: ApplicationCreate, session: SessionDep) -> Application:
    application = Application(
        **data.model_dump(mode="json"),
        status=ApplicationStatus.SAVED,
        history=[StatusChange(from_status=None, to_status=ApplicationStatus.SAVED)],
    )
    session.add(application)
    session.commit()
    return application


@router.get("")
def list_applications(
    session: SessionDep,
    status: ApplicationStatus | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=MAX_INT)] = 0,
) -> ApplicationPage:
    """Lista as candidaturas, das mais recentes para as mais antigas."""
    query = select(Application)
    count = select(func.count()).select_from(Application)
    if status is not None:
        query = query.where(Application.status == status)
        count = count.where(Application.status == status)
    items = session.scalars(query.order_by(Application.id.desc()).limit(limit).offset(offset))
    return ApplicationPage(
        items=[ApplicationRead.model_validate(item) for item in items],
        total=session.scalar(count) or 0,
        limit=limit,
        offset=offset,
    )


@router.get("/{application_id}", response_model=ApplicationRead)
def get_application(application_id: ApplicationId, session: SessionDep) -> Application:
    return _get(session, application_id)


@router.patch("/{application_id}", response_model=ApplicationRead)
def update_application(
    application_id: ApplicationId, data: ApplicationUpdate, session: SessionDep
) -> Application:
    application = _get(session, application_id)
    for field, value in data.model_dump(mode="json", exclude_unset=True).items():
        setattr(application, field, value)
    session.commit()
    return application


@router.delete("/{application_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_application(application_id: ApplicationId, session: SessionDep) -> None:
    session.delete(_get(session, application_id))
    session.commit()


@router.post("/{application_id}/status", response_model=ApplicationRead)
def change_status(
    application_id: ApplicationId, data: StatusUpdate, session: SessionDep
) -> Application:
    # O bloqueio impede que dois pedidos simultâneos saiam do mesmo estado.
    application = _get(session, application_id, lock=True)
    current = application.status
    if data.status not in TRANSITIONS[current]:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Não é possível passar de '{current}' para '{data.status}'.",
        )
    application.status = data.status
    application.history.append(StatusChange(from_status=current, to_status=data.status))
    session.commit()
    return application


@router.get("/{application_id}/history", response_model=list[StatusChangeRead])
def get_history(application_id: ApplicationId, session: SessionDep) -> list[StatusChange]:
    return _get(session, application_id).history
