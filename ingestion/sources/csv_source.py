from typing import List, Dict, Any, Optional
import csv
from datetime import datetime
import logging
from pathlib import Path
from .base import BaseDataSource
from schemas.normalized import NormalizedRecord

logger = logging.getLogger(__name__)


class CSVSource(BaseDataSource):
    """Data source for CSV file ingestion"""
    
    def __init__(self, source_name: str, file_path: str):
        super().__init__(source_name)
        self.file_path = Path(file_path)
        if not self.file_path.exists():
            raise FileNotFoundError(f"CSV file not found: {file_path}")
    
    def extract(self, checkpoint: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """Extract data from CSV file with incremental support"""
        records = []
        last_row_number = checkpoint.get('last_processed_id', 0) if checkpoint else 0
        
        try:
            with open(self.file_path, 'r', encoding='utf-8-sig') as f:
                reader = csv.DictReader(f)
                
                # Normalize headers (strip whitespace)
                reader.fieldnames = [field.strip() for field in reader.fieldnames]
                
                for row_number, row in enumerate(reader, start=1):
                    # Skip already processed rows
                    if row_number <= last_row_number:
                        continue
                    
                    # Clean row data
                    cleaned_row = {k.strip(): v.strip() if v else None 
                                  for k, v in row.items()}
                    cleaned_row['_row_number'] = row_number
                    records.append(cleaned_row)
            
            logger.info(f"Extracted {len(records)} new records from {self.file_path}")
            
        except Exception as e:
            logger.error(f"Failed to read CSV file: {e}")
            raise
        
        # Store raw data
        self._store_raw_data(records)
        return records
    
    def _store_raw_data(self, records: List[Dict[str, Any]]):
        """Store raw CSV data"""
        from services.database import get_db, RawCSVData
        
        with get_db() as db:
            for record in records:
                row_number = record.pop('_row_number')
                raw_record = RawCSVData(
                    source_name=self.source_name,
                    row_number=row_number,
                    raw_json=record
                )
                db.add(raw_record)
            db.commit()
    
    def transform(self, raw_records: List[Dict[str, Any]]) -> List[NormalizedRecord]:
        """Transform CSV records to normalized schema"""
        normalized = []
        
        for record in raw_records:
            try:
                row_number = record.get('_row_number', 0)
                
                # Flexible field mapping
                normalized_record = NormalizedRecord(
                    source_type='csv',
                    source_id=f"{self.source_name}_row_{row_number}",
                    title=self._get_field(record, ['title', 'name', 'product', 'item']),
                    description=self._get_field(record, ['description', 'desc', 'details', 'summary']),
                    category=self._get_field(record, ['category', 'type', 'class', 'group']),
                    value=self._extract_numeric_value(record),
                    timestamp=self._extract_timestamp(record),
                    metadata={
                        'row_number': row_number,
                        'source_file': str(self.file_path.name),
                        **{k: v for k, v in record.items() if k != '_row_number'}
                    }
                )
                normalized.append(normalized_record)
                
            except Exception as e:
                logger.error(f"Failed to transform CSV row {record.get('_row_number')}: {e}")
                continue
        
        return normalized
    
    def _get_field(self, record: Dict[str, Any], possible_names: List[str]) -> Optional[str]:
        """Get field value from multiple possible column names"""
        for name in possible_names:
            # Check exact match
            if name in record and record[name]:
                return str(record[name])
            # Check case-insensitive match
            for key in record.keys():
                if key.lower() == name.lower() and record[key]:
                    return str(record[key])
        return None
    
    def _extract_numeric_value(self, record: Dict[str, Any]) -> Optional[float]:
        """Extract numeric value from CSV record"""
        value_fields = ['value', 'amount', 'price', 'cost', 'total', 'quantity', 'score']
        
        for field in value_fields:
            value = self._get_field(record, [field])
            if value:
                try:
                    # Remove currency symbols and commas
                    cleaned = value.replace('$', '').replace(',', '').strip()
                    return float(cleaned)
                except (ValueError, TypeError):
                    continue
        return None
    
    def _extract_timestamp(self, record: Dict[str, Any]) -> Optional[datetime]:
        """Extract timestamp from CSV record"""
        timestamp_fields = ['timestamp', 'date', 'created_at', 'updated_at', 'datetime']
        
        for field in timestamp_fields:
            value = self._get_field(record, [field])
            if value:
                try:
                    # Try various date formats
                    for fmt in ['%Y-%m-%d', '%Y-%m-%d %H:%M:%S', '%m/%d/%Y', '%d/%m/%Y']:
                        try:
                            return datetime.strptime(value, fmt)
                        except ValueError:
                            continue
                except Exception:
                    continue
        return None