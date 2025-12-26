from typing import List, Dict, Any
from datetime import datetime
import logging
import uuid
from services.database import get_db, ETLRun
from core.checkpoint import CheckpointManager
from ingestion.sources.base import BaseDataSource

logger = logging.getLogger(__name__)


class ETLRunner:
    """Orchestrates ETL pipeline execution with recovery and monitoring"""
    
    def __init__(self, sources: List[BaseDataSource]):
        self.sources = sources
    
    def run_all(self) -> Dict[str, Any]:
        """
        Run ETL for all configured sources
        
        Returns:
            Summary of all runs
        """
        results = {}
        
        for source in self.sources:
            try:
                result = self.run_source(source)
                results[source.source_name] = result
            except Exception as e:
                logger.error(f"Failed to run ETL for {source.source_name}: {e}")
                results[source.source_name] = {
                    'success': False,
                    'error': str(e),
                    'records_processed': 0
                }
        
        return results
    
    def run_source(self, source: BaseDataSource) -> Dict[str, Any]:
        """
        Run ETL for a single source with checkpointing and recovery
        
        Args:
            source: Data source to process
            
        Returns:
            Run summary
        """
        run_id = str(uuid.uuid4())
        start_time = datetime.utcnow()
        
        logger.info(f"Starting ETL run {run_id} for {source.source_name}")
        
        try:
            # Mark as in progress
            CheckpointManager.mark_in_progress(source.source_name)
            
            # Get last checkpoint for incremental ingestion
            checkpoint = CheckpointManager.get_checkpoint(source.source_name)
            
            # Run ETL pipeline
            with get_db() as db:
                records_processed = source.run(db, checkpoint)
            
            end_time = datetime.utcnow()
            duration = (end_time - start_time).total_seconds()
            
            # Save successful checkpoint
            CheckpointManager.mark_success(
                source_name=source.source_name,
                records_processed=records_processed,
                metadata={
                    'run_id': run_id,
                    'duration_seconds': duration
                }
            )
            
            # Record run metadata
            self._record_run(
                run_id=run_id,
                source_name=source.source_name,
                status='success',
                records_processed=records_processed,
                start_time=start_time,
                end_time=end_time,
                duration_seconds=duration
            )
            
            logger.info(
                f"ETL run {run_id} completed successfully: "
                f"{records_processed} records in {duration:.2f}s"
            )
            
            return {
                'success': True,
                'run_id': run_id,
                'records_processed': records_processed,
                'duration_seconds': duration,
                'start_time': start_time.isoformat(),
                'end_time': end_time.isoformat()
            }
            
        except Exception as e:
            end_time = datetime.utcnow()
            duration = (end_time - start_time).total_seconds()
            
            error_msg = str(e)
            logger.error(f"ETL run {run_id} failed: {error_msg}")
            
            # Mark as failed
            CheckpointManager.mark_failure(
                source_name=source.source_name,
                metadata={
                    'run_id': run_id,
                    'error': error_msg,
                    'duration_seconds': duration
                }
            )
            
            # Record failed run
            self._record_run(
                run_id=run_id,
                source_name=source.source_name,
                status='failure',
                records_processed=0,
                start_time=start_time,
                end_time=end_time,
                duration_seconds=duration,
                error_message=error_msg
            )
            
            raise
    
    def _record_run(
        self,
        run_id: str,
        source_name: str,
        status: str,
        records_processed: int,
        start_time: datetime,
        end_time: datetime,
        duration_seconds: float,
        error_message: str = None,
        metadata: Dict[str, Any] = None
    ):
        """Record ETL run metadata"""
        try:
            with get_db() as db:
                run = ETLRun(
                    run_id=run_id,
                    source_name=source_name,
                    status=status,
                    records_processed=records_processed,
                    start_time=start_time,
                    end_time=end_time,
                    duration_seconds=duration_seconds,
                    error_message=error_message,
                    metadata_json=metadata or {}
                )
                db.add(run)
                db.commit()
        except Exception as e:
            logger.error(f"Failed to record run metadata: {e}")
    
    def get_last_run_status(self, source_name: str) -> Dict[str, Any]:
        """Get status of last ETL run for a source"""
        checkpoint = CheckpointManager.get_checkpoint(source_name)
        
        if not checkpoint:
            return {
                'source_name': source_name,
                'status': 'never_run',
                'records_processed': 0
            }
        
        return {
            'source_name': source_name,
            'status': checkpoint.get('last_run_status', 'unknown'),
            'records_processed': checkpoint.get('records_processed', 0),
            'last_success_at': checkpoint.get('last_success_at'),
            'last_failure_at': checkpoint.get('last_failure_at')
        }