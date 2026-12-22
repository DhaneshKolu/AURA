from celery import Celery
from celery.concurrency.solo import TaskPool as SoloPool
from celery.signals import worker_ready

from app.core.config import settings
from app.services.embedding_service import EmbeddingService


@worker_ready.connect
def warm_solo_encoder(sender, **kwargs):
    # The prefork parent does not run tasks. Never load a model there.
    if settings.EMBEDDING_WARMUP and isinstance(sender.pool, SoloPool):
        EmbeddingService.start_warmup()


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
