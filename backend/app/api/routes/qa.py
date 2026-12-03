import uuid

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db

from app.models import Project, TestRun, Finding

from app.schemas.project import (
    ProjectCreate,
    ProjectUpdate,
    ProjectRead,
)

from app.schemas.test_run import (
    TestRunCreate,
    TestRunRead,
)

from app.schemas.finding import (
    FindingCreate,
    FindingRead,
)


router = APIRouter(
    prefix="/api",
    tags=["TestPilot QA"],
)


# ==================================================
# PROJECT APIs
# ==================================================


@router.post(
    "/projects",
    response_model=ProjectRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_project(
    data: ProjectCreate,
    db: AsyncSession = Depends(get_db),
):

    project = Project(
        **data.model_dump()
    )

    db.add(project)

    await db.commit()

    await db.refresh(project)

    return project


@router.get(
    "/projects",
    response_model=list[ProjectRead],
)
async def list_projects(
    db: AsyncSession = Depends(get_db),
):

    result = await db.scalars(
        select(Project).order_by(
            Project.created_at.desc()
        )
    )

    return list(result.all())


@router.get(
    "/projects/{project_id}",
    response_model=ProjectRead,
)
async def get_project(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):

    project = await db.get(Project, project_id)

    if not project:

        raise HTTPException(
            status_code=404,
            detail="Project not found",
        )

    return project


@router.patch(
    "/projects/{project_id}",
    response_model=ProjectRead,
)
async def update_project(
    project_id: uuid.UUID,
    data: ProjectUpdate,
    db: AsyncSession = Depends(get_db),
):

    project = await db.get(Project, project_id)

    if not project:

        raise HTTPException(
            status_code=404,
            detail="Project not found",
        )

    updates = data.model_dump(
        exclude_unset=True
    )

    if "name" in updates and updates["name"] is None:

        raise HTTPException(
            status_code=422,
            detail="Project name cannot be null",
        )

    for key, value in updates.items():

        setattr(project, key, value)

    await db.commit()

    await db.refresh(project)

    return project


@router.delete(
    "/projects/{project_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_project(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):

    project = await db.get(Project, project_id)

    if not project:

        raise HTTPException(
            status_code=404,
            detail="Project not found",
        )

    await db.delete(project)

    await db.commit()


# ==================================================
# TEST RUN APIs
# ==================================================


@router.post(
    "/projects/{project_id}/runs",
    response_model=TestRunRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_test_run(
    project_id: uuid.UUID,
    data: TestRunCreate,
    db: AsyncSession = Depends(get_db),
):

    project = await db.get(Project, project_id)

    if not project:

        raise HTTPException(
            status_code=404,
            detail="Project not found",
        )

    test_run = TestRun(
        project_id=project_id,
        **data.model_dump(),
    )

    db.add(test_run)

    await db.commit()

    await db.refresh(test_run)

    return test_run


@router.get(
    "/projects/{project_id}/runs",
    response_model=list[TestRunRead],
)
async def list_test_runs(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):

    project = await db.get(Project, project_id)

    if not project:

        raise HTTPException(
            status_code=404,
            detail="Project not found",
        )

    result = await db.scalars(
        select(TestRun)
        .where(TestRun.project_id == project_id)
        .order_by(TestRun.created_at.desc())
    )

    return list(result.all())


@router.get(
    "/runs/{run_id}",
    response_model=TestRunRead,
)
async def get_test_run(
    run_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):

    test_run = await db.get(TestRun, run_id)

    if not test_run:

        raise HTTPException(
            status_code=404,
            detail="Test run not found",
        )

    return test_run


# ==================================================
# FINDING APIs
# ==================================================


@router.post(
    "/runs/{run_id}/findings",
    response_model=FindingRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_finding(
    run_id: uuid.UUID,
    data: FindingCreate,
    db: AsyncSession = Depends(get_db),
):

    test_run = await db.get(TestRun, run_id)

    if not test_run:

        raise HTTPException(
            status_code=404,
            detail="Test run not found",
        )

    finding = Finding(
        test_run_id=run_id,
        **data.model_dump(),
    )

    db.add(finding)

    await db.commit()

    await db.refresh(finding)

    return finding


@router.get(
    "/runs/{run_id}/findings",
    response_model=list[FindingRead],
)
async def list_findings(
    run_id: uuid.UUID,
    severity: str | None = None,
    is_bug: bool | None = None,
    db: AsyncSession = Depends(get_db),
):

    test_run = await db.get(TestRun, run_id)

    if not test_run:

        raise HTTPException(
            status_code=404,
            detail="Test run not found",
        )

    query = select(Finding).where(
        Finding.test_run_id == run_id
    )

    if severity:

        query = query.where(
            Finding.severity == severity.lower()
        )

    if is_bug is not None:

        query = query.where(
            Finding.is_bug == is_bug
        )

    query = query.order_by(
        Finding.created_at.desc()
    )

    result = await db.scalars(query)

    return list(result.all())


@router.get(
    "/runs",
    response_model=list[TestRunRead],
)
async def list_all_test_runs(
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
):

    limit = min(max(limit, 1), 500)

    result = await db.scalars(
        select(TestRun)
        .order_by(TestRun.created_at.desc())
        .limit(limit)
    )

    return list(result.all())

@router.get(
    "/findings",
    response_model=list[FindingRead],
)
async def list_all_findings(
    project_id: uuid.UUID | None = None,
    severity: str | None = None,
    category: str | None = None,
    is_bug: bool | None = None,
    limit: int = 200,
    db: AsyncSession = Depends(get_db),
):

    limit = min(max(limit, 1), 500)

    query = (
        select(Finding)
        .join(
            TestRun,
            Finding.test_run_id == TestRun.id,
        )
    )

    if project_id:
        query = query.where(
            TestRun.project_id == project_id
        )

    if severity:
        query = query.where(
            Finding.severity == severity.lower()
        )

    if category:
        query = query.where(
            Finding.category == category.lower()
        )

    if is_bug is not None:
        query = query.where(
            Finding.is_bug == is_bug
        )

    query = (
        query
        .order_by(Finding.created_at.desc())
        .limit(limit)
    )

    result = await db.scalars(query)

    return list(result.all())