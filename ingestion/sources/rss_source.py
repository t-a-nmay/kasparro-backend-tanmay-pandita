from typing import List, Dict, Any, Optional
import feedparser
from datetime import datetime
import logging
from .base import BaseDataSource
from schemas.normalized import NormalizedRecord

logger = logging.getLogger(__name__)


class RSSSource(BaseDataSource):
    """Data source for RSS feed ingestion"""
    
    def __init__(self, source_name: str, feed_url: str):
        super().__init__(source_name)
        self.feed_url = feed_url
    
    def extract(self, checkpoint: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """Extract data from RSS feed with incremental support"""
        try:
            feed = feedparser.parse(self.feed_url)
            
            if feed.bozo:
                logger.warning(f"RSS feed has parsing issues: {feed.bozo_exception}")
            
            records = []
            last_timestamp = None
            if checkpoint and checkpoint.get('last_processed_timestamp'):
                last_timestamp = checkpoint['last_processed_timestamp']
            
            for entry in feed.entries:
                # Get entry timestamp
                entry_time = self._get_entry_time(entry)
                
                # Skip if already processed
                if last_timestamp and entry_time and entry_time <= last_timestamp:
                    continue
                
                record = {
                    'id': entry.get('id', entry.get('link', '')),
                    'title': entry.get('title', ''),
                    'summary': entry.get('summary', entry.get('description', '')),
                    'link': entry.get('link', ''),
                    'published': self._format_time(entry_time),
                    'author': entry.get('author', ''),
                    'categories': [tag.get('term', '') for tag in entry.get('tags', [])],
                    'raw_entry': dict(entry)
                }
                records.append(record)
            
            logger.info(f"Extracted {len(records)} new entries from RSS feed")
            
        except Exception as e:
            logger.error(f"Failed to parse RSS feed: {e}")
            return []
        
        # Store raw data
        self._store_raw_data(records)
        return records
    
    def _store_raw_data(self, records: List[Dict[str, Any]]):
        """Store raw RSS data"""
        from services.database import get_db, RawRSSData
        
        with get_db() as db:
            for record in records:
                raw_record = RawRSSData(
                    source_id=f"{self.source_name}_{record.get('id', '')}",
                    raw_json=record
                )
                db.merge(raw_record)
            db.commit()
    
    def transform(self, raw_records: List[Dict[str, Any]]) -> List[NormalizedRecord]:
        """Transform RSS records to normalized schema"""
        normalized = []
        
        for record in raw_records:
            try:
                source_id = record.get('id', record.get('link', ''))
                categories = record.get('categories', [])
                category = categories[0] if categories else None
                
                normalized_record = NormalizedRecord(
                    source_type='rss',
                    source_id=f"{self.source_name}_{source_id}",
                    title=record.get('title', ''),
                    description=record.get('summary', ''),
                    category=category,
                    value=None,  # RSS feeds typically don't have numeric values
                    timestamp=self._parse_timestamp(record.get('published')),
                    metadata={
                        'link': record.get('link', ''),
                        'author': record.get('author', ''),
                        'categories': categories,
                        'source_feed': self.feed_url
                    }
                )
                normalized.append(normalized_record)
                
            except Exception as e:
                logger.error(f"Failed to transform RSS entry {record.get('id')}: {e}")
                continue
        
        return normalized
    
    def _get_entry_time(self, entry) -> Optional[datetime]:
        """Extract timestamp from RSS entry"""
        time_fields = ['published_parsed', 'updated_parsed', 'created_parsed']
        
        for field in time_fields:
            if hasattr(entry, field):
                time_tuple = getattr(entry, field)
                if time_tuple:
                    try:
                        return datetime(*time_tuple[:6])
                    except (TypeError, ValueError):
                        continue
        return None
    
    def _format_time(self, dt: Optional[datetime]) -> Optional[str]:
        """Format datetime to ISO string"""
        return dt.isoformat() if dt else None
    
    def _parse_timestamp(self, timestamp_str: Optional[str]) -> Optional[datetime]:
        """Parse ISO timestamp string"""
        if not timestamp_str:
            return None
        try:
            return datetime.fromisoformat(timestamp_str)
        except (ValueError, TypeError):
            return None