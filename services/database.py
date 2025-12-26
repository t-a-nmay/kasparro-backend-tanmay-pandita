from sqlalchemy import create_engine, MetaData, Table, Column, Integer, String, DateTime, Float, Boolean, Text, JSON
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.pool import QueuePool
from contextlib import contextmanager
from core.config import get_settings
from datetime import datetime

settings = get_settings()
Base = declarative_base()

# Database engine
engine = create_engine(
    settings.database_url,
    poolclass=QueuePool,
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


# Checkpoint table for incremental ingestion
class ETLCheckpoint(Base):
    __tablename__ = "etl_checkpoints"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    source_name = Column(String(100), nullable=False, unique=True)
    last_processed_id = Column(String(255))
    last_processed_timestamp = Column(DateTime)
    records_processed = Column(Integer, default=0)
    last_run_status = Column(String(50))
    last_success_at = Column(DateTime)
    last_failure_at = Column(DateTime)
    metadata_json = Column(JSON)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# Raw data tables
class RawAPIData(Base):
    __tablename__ = "raw_api_data"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    source_id = Column(String(255), unique=True)
    raw_json = Column(JSON)
    ingested_at = Column(DateTime, default=datetime.utcnow)


class RawCSVData(Base):
    __tablename__ = "raw_csv_data"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    source_name = Column(String(100))
    row_number = Column(Integer)
    raw_json = Column(JSON)
    ingested_at = Column(DateTime, default=datetime.utcnow)


class RawRSSData(Base):
    __tablename__ = "raw_rss_data"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    source_id = Column(String(255), unique=True)
    raw_json = Column(JSON)
    ingested_at = Column(DateTime, default=datetime.utcnow)


# Normalized data table
class NormalizedData(Base):
    __tablename__ = "normalized_data"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    source_type = Column(String(50))
    source_id = Column(String(255), unique=True)
    title = Column(String(500))
    description = Column(Text)
    category = Column(String(100))
    value = Column(Float)
    timestamp = Column(DateTime)
    metadata_json = Column(JSON)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# ETL run metadata
class ETLRun(Base):
    __tablename__ = "etl_runs"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(100), unique=True)
    source_name = Column(String(100))
    status = Column(String(50))
    records_processed = Column(Integer, default=0)
    records_failed = Column(Integer, default=0)
    start_time = Column(DateTime)
    end_time = Column(DateTime)
    duration_seconds = Column(Float)
    error_message = Column(Text)
    metadata_json = Column(JSON)


def init_db():
    """Initialize database tables"""
    Base.metadata.create_all(bind=engine)


@contextmanager
def get_db():
    """Database session context manager"""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def check_db_connection() -> bool:
    """Check database connectivity"""
    try:
        with get_db() as db:
            db.execute("SELECT 1")
        return True
    except Exception:
        return False