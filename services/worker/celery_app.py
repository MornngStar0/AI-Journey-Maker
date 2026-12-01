from app.core.config import get_settings
from celery import Celery

settings = get_settings()

celery_app = Celery(
    "ai_journey_maker",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["services.worker.tasks.pipeline_tasks"],
)

celery_app.conf.update(
    task_always_eager=settings.CELERY_TASK_ALWAYS_EAGER,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_default_queue="ingestion",
    task_routes={
        "services.worker.tasks.pipeline_tasks.run_session_pipeline_task": {"queue": "ai_workflow"},
        "services.worker.tasks.pipeline_tasks.run_pdf_export_task": {"queue": "exports"},
    },
    task_soft_time_limit=600,
    task_time_limit=720,
)
