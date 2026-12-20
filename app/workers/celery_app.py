from celery import Celery

from app.core.config import settings


celery_app = Celery(
    "aura",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
)

celery_app.autodiscover_tasks(
    ["app.workers"]
)

celery_app.conf.beat_schedule = {
    "review-skills": {
        "task": "app.workers.tasks.review_skills",
        "schedule": 21600.0,
    }
}
