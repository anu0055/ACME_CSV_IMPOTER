"""
Celery application configuration.
Configures broker, backend, and task settings.
"""
from celery import Celery
from app.config import settings

# Initialize Celery app
celery_app = Celery(
    "acme_tasks",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.tasks.csv_import", "app.tasks.webhooks"]
)

# Celery configuration
celery_app.conf.update(
    task_track_started=settings.CELERY_TASK_TRACK_STARTED,
    task_time_limit=settings.CELERY_TASK_TIME_LIMIT,
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    worker_prefetch_multiplier=1,  # Process one task at a time
    worker_max_tasks_per_child=1000,  # Restart worker after 1000 tasks
)

# Auto-discover tasks
celery_app.autodiscover_tasks(['app.tasks'])