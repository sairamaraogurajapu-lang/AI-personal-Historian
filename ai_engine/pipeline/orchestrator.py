import logging
from sqlalchemy.orm import Session
from ai_engine.pipeline.pipeline import run_ai_pipeline, run_diary_pipeline

logger = logging.getLogger("app.ai_engine.pipeline.orchestrator")

class AIOrchestrator:
    @staticmethod
    def trigger_processing(db: Session, upload_id: int) -> bool:
        """
        Public static interface to trigger AI pipeline processing on an upload.
        """
        logger.info(f"AIOrchestrator: Triggered processing for upload {upload_id}")
        return run_ai_pipeline(db, upload_id)

    @staticmethod
    def trigger_diary_processing(db: Session, entry_id: int) -> bool:
        """
        Public static interface to trigger AI pipeline processing on a diary entry.
        """
        logger.info(f"AIOrchestrator: Triggered processing for diary entry {entry_id}")
        return run_diary_pipeline(db, entry_id)

