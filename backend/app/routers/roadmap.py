"""Personalized Learning Roadmap endpoints (ROADMAP Phase 2)."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from .. import learning
from ..database import get_db
from ..models import LearningRoadmap, RoadmapTask, User, utcnow
from ..schemas import (
    GenerateRoadmapRequest,
    RoadmapOut,
    RoadmapTaskOut,
    UpdateRoadmapTaskRequest,
)
from ..security import get_current_user

router = APIRouter(prefix="/roadmap", tags=["roadmap"])


def _out(roadmap: LearningRoadmap) -> RoadmapOut:
    tasks = roadmap.tasks
    done = sum(1 for task in tasks if task.completed)
    return RoadmapOut(
        id=roadmap.id, duration_days=roadmap.duration_days,
        weak_topics=roadmap.weak_topics, summary=roadmap.summary,
        source=roadmap.source, based_on_sessions=roadmap.based_on_sessions,
        completion_percent=round(done / len(tasks) * 100, 1) if tasks else 0.0,
        tasks=[
            RoadmapTaskOut(
                id=t.id, day_number=t.day_number, title=t.title,
                description=t.description, topic=t.topic, practice=t.practice,
                completed=t.completed, completed_at=t.completed_at,
            )
            for t in tasks
        ],
        created_at=roadmap.created_at, updated_at=roadmap.updated_at,
    )


def _get_owned(db: Session, roadmap_id: int, user: User) -> LearningRoadmap:
    roadmap = (
        db.query(LearningRoadmap)
        .filter(LearningRoadmap.id == roadmap_id, LearningRoadmap.user_id == user.id)
        .first()
    )
    if roadmap is None:
        raise HTTPException(status_code=404, detail="Roadmap not found")
    return roadmap


@router.post("/generate", response_model=RoadmapOut, status_code=201)
def generate_roadmap(
    payload: GenerateRoadmapRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    weak_topics, session_count = learning.analyze_weak_topics(db, current_user.id)
    draft, source = learning.generate_roadmap(weak_topics, payload.duration_days)
    roadmap = LearningRoadmap(
        user_id=current_user.id, duration_days=payload.duration_days,
        summary=draft.summary, source=source, based_on_sessions=session_count,
    )
    roadmap.weak_topics = weak_topics
    db.add(roadmap)
    db.flush()
    for task in draft.tasks:
        db.add(RoadmapTask(
            roadmap_id=roadmap.id, day_number=task.day_number,
            title=task.title, description=task.description,
            topic=task.topic, practice=task.practice,
        ))
    db.commit()
    db.refresh(roadmap)
    return _out(roadmap)


@router.get("/current", response_model=RoadmapOut | None)
def current_roadmap(
    duration_days: int = Query(default=7),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if duration_days not in (7, 30):
        raise HTTPException(status_code=422, detail="duration_days must be 7 or 30")
    roadmap = (
        db.query(LearningRoadmap)
        .filter(
            LearningRoadmap.user_id == current_user.id,
            LearningRoadmap.duration_days == duration_days,
        )
        .order_by(LearningRoadmap.created_at.desc(), LearningRoadmap.id.desc())
        .first()
    )
    return _out(roadmap) if roadmap else None


@router.get("", response_model=list[RoadmapOut])
def list_roadmaps(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    roadmaps = (
        db.query(LearningRoadmap)
        .filter(LearningRoadmap.user_id == current_user.id)
        .order_by(LearningRoadmap.created_at.desc(), LearningRoadmap.id.desc())
        .limit(20)
        .all()
    )
    return [_out(r) for r in roadmaps]


@router.get("/{roadmap_id}", response_model=RoadmapOut)
def get_roadmap(
    roadmap_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return _out(_get_owned(db, roadmap_id, current_user))


@router.patch("/tasks/{task_id}", response_model=RoadmapOut)
def update_task(
    task_id: int,
    payload: UpdateRoadmapTaskRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    task = (
        db.query(RoadmapTask)
        .join(LearningRoadmap, RoadmapTask.roadmap_id == LearningRoadmap.id)
        .filter(RoadmapTask.id == task_id, LearningRoadmap.user_id == current_user.id)
        .first()
    )
    if task is None:
        raise HTTPException(status_code=404, detail="Roadmap task not found")
    task.completed = payload.completed
    task.completed_at = utcnow() if payload.completed else None
    db.commit()
    db.refresh(task)
    return _out(task.roadmap)
