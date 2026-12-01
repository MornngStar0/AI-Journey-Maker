from uuid import UUID

from app.core.database import SessionLocal

from services.worker.celery_app import celery_app
from services.worker.pipelines.orchestrator import execute_processing_job
from services.worker.pipelines.pdf_export import execute_pdf_export


@celery_app.task(
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=120,
    max_retries=3,
)
def run_session_pipeline_task(self, job_id: str) -> dict:
    db = SessionLocal()
    try:
        job = execute_processing_job(db, UUID(job_id))
        return {"job_id": str(job.id), "status": job.status}
    finally:
        db.close()


@celery_app.task(
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=120,
    max_retries=2,
)
def run_pdf_export_task(self, export_id: str) -> dict:
    db = SessionLocal()
    try:
        exp = execute_pdf_export(db, UUID(export_id))
        return {"export_id": str(exp.id), "status": exp.status}
    finally:
        db.close()
