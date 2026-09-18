from celery.result import AsyncResult
from fastapi import APIRouter

from app.workers.celery_app import celery_app
from app.workers.tasks import add_numbers


router = APIRouter(
    prefix="/tasks",
    tags=["Tasks"],
)


@router.post("/add")
def add_task(a: int, b: int):
    task = add_numbers.delay(a, b)

    return {
        "task_id": task.id,
        "status": "queued",
    }


@router.get("/{task_id}")
def get_task_status(task_id: str):
    task = AsyncResult(
        task_id,
        app=celery_app,
    )

    response = {
        "task_id": task_id,
        "status": task.status,
    }

    if task.ready():
        response["result"] = task.result

    return response