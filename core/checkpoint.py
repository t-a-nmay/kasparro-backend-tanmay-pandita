from typing import Optional, Dict, Any
from datetime import datetime
import logging
from services.database import get_db, ETLCheckpoint

logger = logging.getLogger(__name__)


class CheckpointManager:
    """Manages ETL checkpoints for incremental ingestion and recovery"""
    
    @staticmethod
    def get_checkpoint(source_name: str) -> Optional[Dict[str, Any]]:
        """
        Get last checkpoint for a source
        
        Args:
            source_name: Name of the data source
            
        Returns:
            Dictionary with checkpoint data or None
        """
        try:
            with get_db() as db:
                checkpoint = db.query(ETLCheckpoint).filter_by(
                    source_name=source_name
                ).first()
                
                if not checkpoint:
                    return None
                
                return {
                    'last_processed_id': checkpoint.last_processed_id,
                    'last_processed_timestamp': checkpoint.last_processed_timestamp,
                    'records_processed': checkpoint.records_processed,
                    'last_run_status': checkpoint.last_run_status,
                    'last_success_at': checkpoint.last_success_at,
                    'last_failure_at': checkpoint.last_failure_at,
                    'metadata': checkpoint.metadata_json or {}
                }
        except Exception as e:
            logger.error(f"Failed to get checkpoint for {source_name}: {e}")
            return None
    
    @staticmethod
    def save_checkpoint(
        source_name: str,
        last_processed_id: Optional[str] = None,
        last_processed_timestamp: Optional[datetime] = None,
        records_processed: int = 0,
        status: str = 'success',
        metadata: Optional[Dict[str, Any]] = None
    ):
        """
        Save checkpoint for a source
        
        Args:
            source_name: Name of the data source
            last_processed_id: ID of last processed record
            last_processed_timestamp: Timestamp of last processed record
            records_processed: Number of records processed
            status: Status of the run ('success', 'failure', 'in_progress')
            metadata: Additional metadata to store
        """
        try:
            with get_db() as db:
                checkpoint = db.query(ETLCheckpoint).filter_by(
                    source_name=source_name
                ).first()
                
                now = datetime.utcnow()
                
                if checkpoint:
                    # Update existing checkpoint
                    if last_processed_id:
                        checkpoint.last_processed_id = last_processed_id
                    if last_processed_timestamp:
                        checkpoint.last_processed_timestamp = last_processed_timestamp
                    checkpoint.records_processed = records_processed
                    checkpoint.last_run_status = status
                    
                    if status == 'success':
                        checkpoint.last_success_at = now
                    elif status == 'failure':
                        checkpoint.last_failure_at = now
                    
                    if metadata:
                        checkpoint.metadata_json = metadata
                    
                    checkpoint.updated_at = now
                else:
                    # Create new checkpoint
                    checkpoint = ETLCheckpoint(
                        source_name=source_name,
                        last_processed_id=last_processed_id,
                        last_processed_timestamp=last_processed_timestamp,
                        records_processed=records_processed,
                        last_run_status=status,
                        last_success_at=now if status == 'success' else None,
                        last_failure_at=now if status == 'failure' else None,
                        metadata_json=metadata or {}
                    )
                    db.add(checkpoint)
                
                db.commit()
                logger.info(f"Checkpoint saved for {source_name}: {records_processed} records, status={status}")
                
        except Exception as e:
            logger.error(f"Failed to save checkpoint for {source_name}: {e}")
            raise
    
    @staticmethod
    def mark_in_progress(source_name: str):
        """Mark a source as currently being processed"""
        CheckpointManager.save_checkpoint(
            source_name=source_name,
            status='in_progress'
        )
    
    @staticmethod
    def mark_success(
        source_name: str,
        last_processed_id: Optional[str] = None,
        last_processed_timestamp: Optional[datetime] = None,
        records_processed: int = 0,
        metadata: Optional[Dict[str, Any]] = None
    ):
        """Mark a source run as successful"""
        CheckpointManager.save_checkpoint(
            source_name=source_name,
            last_processed_id=last_processed_id,
            last_processed_timestamp=last_processed_timestamp,
            records_processed=records_processed,
            status='success',
            metadata=metadata
        )
    
    @staticmethod
    def mark_failure(
        source_name: str,
        metadata: Optional[Dict[str, Any]] = None
    ):
        """Mark a source run as failed"""
        CheckpointManager.save_checkpoint(
            source_name=source_name,
            status='failure',
            metadata=metadata
        )