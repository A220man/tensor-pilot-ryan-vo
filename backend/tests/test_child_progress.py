from datetime import datetime, timezone
"""Tests for child learning progress tracker (Issue #16)."""
import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import uuid4

from app.main import app
from app.core.database import _test_db_context
from app.models import Concept, Subject, Domain, ChildProgress
from app.models.child_progress import ChildProgressState


@pytest.fixture
async def session_maker():
    """Create a test database session maker using in-memory SQLite."""
    async with _test_db_context() as sm:
        yield sm


@pytest.fixture
async def db_session(session_maker):
    """Create a test database session."""
    async with session_maker() as session:
        yield session


@pytest.fixture
async def test_subject(db_session):
    """Create a test subject."""
    subject = Subject(id=str(uuid4()), name="Mathematics", color="#FF0000", age_min=5, age_max=18)
    db_session.add(subject)
    await db_session.flush()
    return subject


@pytest.fixture
async def test_domain(db_session, test_subject):
    """Create a test domain."""
    domain = Domain(id=str(uuid4()), name="Algebra", color="#00FF00", subject_id=test_subject.id)
    db_session.add(domain)
    await db_session.flush()
    return domain


@pytest.fixture
async def test_concept(db_session, test_subject, test_domain):
    """Create a test concept."""
    concept = Concept(
        id=str(uuid4()),
        name="Algebra Basics",
        description="Basic algebra concepts",
        subject_id=test_subject.id,
        domain_id=test_domain.id,
        difficulty="beginner",
    )
    db_session.add(concept)
    await db_session.flush()
    return concept


# Override the get_db dependency for tests
@pytest.fixture(autouse=True)
async def override_get_db(session_maker):
    async def _get_test_db():
        async with _test_db_context() as db:
            yield db

    from app.core.database import get_db
    app.dependency_overrides[get_db] = _get_test_db
    yield
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_list_child_progress_empty(db_session: AsyncSession):
    """List child progress entries - empty list when none exist."""
    result = await db_session.execute(select(ChildProgress))
    rows = result.scalars().all()
    assert len(rows) == 0


@pytest.mark.asyncio
async def test_create_child_progress_not_started(db_session: AsyncSession, test_concept: Concept):
    """Create child progress entry with state not_started."""
    progress = ChildProgress(
        id=str(uuid4()),
        child_id=str(uuid4()),
        concept_id=test_concept.id,
        state=ChildProgressState.not_started,
    )
    db_session.add(progress)
    await db_session.flush()
    await db_session.refresh(progress)
    
    assert progress.state == ChildProgressState.not_started
    assert progress.to_dict()["state"] == "not_started"


@pytest.mark.asyncio
async def test_create_child_progress_learning(db_session: AsyncSession, test_concept: Concept):
    """Create child progress entry with state learning."""
    progress = ChildProgress(
        id=str(uuid4()),
        child_id=str(uuid4()),
        concept_id=test_concept.id,
        state=ChildProgressState.learning,
    )
    db_session.add(progress)
    await db_session.flush()
    await db_session.refresh(progress)
    
    assert progress.state == ChildProgressState.learning
    assert progress.to_dict()["state"] == "learning"


@pytest.mark.asyncio
async def test_create_child_progress_known(db_session: AsyncSession, test_concept: Concept):
    """Create child progress entry with state known."""
    progress = ChildProgress(
        id=str(uuid4()),
        child_id=str(uuid4()),
        concept_id=test_concept.id,
        state=ChildProgressState.known,
    )
    db_session.add(progress)
    await db_session.flush()
    await db_session.refresh(progress)
    
    assert progress.state == ChildProgressState.known
    assert progress.to_dict()["state"] == "known"


@pytest.mark.asyncio
async def test_create_child_progress_evidence_assessed(db_session: AsyncSession, test_concept: Concept):
    """Create child progress entry with state evidence_assessed."""
    progress = ChildProgress(
        id=str(uuid4()),
        child_id=str(uuid4()),
        concept_id=test_concept.id,
        state=ChildProgressState.evidence_assessed,
    )
    db_session.add(progress)
    await db_session.flush()
    await db_session.refresh(progress)
    
    assert progress.state == ChildProgressState.evidence_assessed
    assert progress.to_dict()["state"] == "evidence_assessed"


@pytest.mark.asyncio
async def test_update_child_progress_state(db_session: AsyncSession, test_concept: Concept):
    """Update child progress state from not_started to learning to known."""
    progress = ChildProgress(
        id=str(uuid4()),
        child_id=str(uuid4()),
        concept_id=test_concept.id,
        state=ChildProgressState.not_started,
    )
    db_session.add(progress)
    await db_session.flush()
    
    # Update to learning
    progress.state = ChildProgressState.learning
    await db_session.flush()
    await db_session.refresh(progress)
    assert progress.state == ChildProgressState.learning
    
    # Update to known
    progress.state = ChildProgressState.known
    await db_session.flush()
    await db_session.refresh(progress)
    assert progress.state == ChildProgressState.known


@pytest.mark.asyncio
async def test_child_progress_unique_per_child_concept(db_session: AsyncSession, test_concept: Concept):
    """Each child should have one progress entry per concept."""
    # Create progress for child1
    progress1 = ChildProgress(
        id=str(uuid4()),
        child_id=str(uuid4()),
        concept_id=test_concept.id,
        state=ChildProgressState.learning,
    )
    db_session.add(progress1)
    await db_session.flush()
    
    # Create progress for child2 (different child_id)
    progress2 = ChildProgress(
        id=str(uuid4()),
        child_id=str(uuid4()),
        concept_id=test_concept.id,
        state=ChildProgressState.known,
    )
    db_session.add(progress2)
    await db_session.flush()
    
    # Both should coexist
    result = await db_session.execute(select(ChildProgress).where(ChildProgress.concept_id == test_concept.id))
    rows = result.scalars().all()
    assert len(rows) == 2


@pytest.mark.asyncio
async def test_child_progress_serialization(db_session: AsyncSession, test_concept: Concept):
    """Test ChildProgress to_dict serialization."""
    progress = ChildProgress(
        id=str(uuid4()),
        child_id=str(uuid4()),
        concept_id=test_concept.id,
        state=ChildProgressState.evidence_assessed,
        started_at=None,
        completed_at=None,
    )
    db_session.add(progress)
    await db_session.flush()
    
    d = progress.to_dict()
    assert d["state"] == "evidence_assessed"
    assert d["child_id"] is not None
    assert d["concept_id"] == test_concept.id
    assert isinstance(d["updated_at"], str)

@pytest.mark.asyncio
async def test_update_child_progress_endpoint_lifecycle(session_maker, test_concept: Concept):
    """PATCH-style update endpoint sets started_at/completed_at via the route."""
    from app.api.routes.child_progress import update_child_progress
    from app.core.database import get_db

    async def _get_test_db():
        async with _test_db_context() as db:
            yield db

    app.dependency_overrides[get_db] = _get_test_db
    try:
        # Create a fresh entry via the create route logic
        async with session_maker() as session:
            progress = ChildProgress(
                id=str(uuid4()),
                child_id=str(uuid4()),
                concept_id=test_concept.id,
                state=ChildProgressState.not_started,
            )
            session.add(progress)
            await session.commit()
            await session.refresh(progress)
            pid = progress.id

        # learning -> started_at set, completed_at None
        async with session_maker() as session:
            updated = await update_child_progress(pid, ChildProgressState.learning, session)
        assert updated["state"] == "learning"
        assert updated["started_at"] is not None
        assert updated["completed_at"] is None

        # known -> completed_at set
        async with session_maker() as session:
            updated = await update_child_progress(pid, ChildProgressState.known, session)
        assert updated["state"] == "known"
        assert updated["started_at"] is not None
        assert updated["completed_at"] is not None

        # not_started -> reset both
        async with session_maker() as session:
            updated = await update_child_progress(pid, ChildProgressState.not_started, session)
        assert updated["state"] == "not_started"
        assert updated["started_at"] is None
        assert updated["completed_at"] is None
    finally:
        app.dependency_overrides.clear()

@pytest.mark.asyncio
async def test_child_progress_known_to_evidence_assessed_then_learning(db_session: AsyncSession, test_concept: Concept):
    """Test transitioning from known -> evidence_assessed -> learning with timestamp handling."""
    progress = ChildProgress(
        id=str(uuid4()),
        child_id=str(uuid4()),
        concept_id=test_concept.id,
        state=ChildProgressState.known,
        started_at=datetime.now(timezone.utc),
        completed_at=datetime.now(timezone.utc),
    )
    db_session.add(progress)
    await db_session.flush()

    # known -> evidence_assessed: timestamps should be preserved
    async with session_maker() as session:
        updated = await update_child_progress(progress.id, ChildProgressState.evidence_assessed, session)
    assert updated["state"] == "evidence_assessed"
    assert updated["started_at"] is not None
    assert updated["completed_at"] is not None

    # evidence_assessed -> learning: completed_at should be cleared, started_at preserved
    async with session_maker() as session:
        updated = await update_child_progress(progress.id, ChildProgressState.learning, session)
    assert updated["state"] == "learning"
    assert updated["started_at"] is not None
    assert updated["completed_at"] is None

@pytest.mark.asyncio
async def test_child_progress_known_to_evidence_assessed_then_learning(db_session: AsyncSession, test_concept: Concept):
    """Test transitioning from known -> evidence_assessed -> learning with timestamp handling."""
    from datetime import datetime, timezone
    from app.models.child_progress import ChildProgressState
    from app.api.routes.child_progress import update_child_progress

    progress = ChildProgress(
        id=str(uuid4()),
        child_id=str(uuid4()),
        concept_id=test_concept.id,
        state=ChildProgressState.known,
        started_at=datetime.now(timezone.utc),
        completed_at=datetime.now(timezone.utc),
    )
    db_session.add(progress)
    await db_session.flush()

    # known -> evidence_assessed: timestamps should be preserved
    updated = await update_child_progress(progress.id, ChildProgressState.evidence_assessed, db_session)
    assert updated["state"] == "evidence_assessed"
    assert updated["started_at"] is not None
    assert updated["completed_at"] is not None

    # evidence_assessed -> learning: completed_at should be cleared, started_at preserved
    updated = await update_child_progress(progress.id, ChildProgressState.learning, db_session)
    assert updated["state"] == "learning"
    assert updated["started_at"] is not None
    assert updated["completed_at"] is None
