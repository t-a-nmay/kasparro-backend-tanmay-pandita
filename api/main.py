from fastapi import FastAPI, Query, HTTPException, Request
from fastapi.responses import JSONResponse
from typing import Optional, List
from datetime import datetime
import time
import uuid
import logging
from services.database import get_db, NormalizedData, check_db_connection, init_db
from core.checkpoint import CheckpointManager
from schemas.normalized import APIResponse, ETLStats
from sqlalchemy import desc

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Kasparro ETL API",
    description="Production-grade ETL pipeline with RESTful API",
    version="1.0.0"
)


@app.on_event("startup")
async def startup_event():
    """Initialize database on startup"""
    logger.info("Initializing database...")
    init_db()
    logger.info("Database initialized successfully")


@app.middleware("http")
async def add_request_metadata(request: Request, call_next):
    """Add request ID and timing to all responses"""
    request_id = str(uuid.uuid4())
    request.state.request_id = request_id
    request.state.start_time = time.time()
    
    response = await call_next(request)
    
    response.headers["X-Request-ID"] = request_id
    return response


@app.get("/health")
async def health_check():
    """
    Health check endpoint
    
    Returns database connectivity and ETL status
    """
    db_connected = check_db_connection()
    
    # Get ETL status for all sources
    etl_status = {}
    source_names = ['api_source', 'csv_source_1', 'rss_source']  # Configure your sources
    
    for source_name in source_names:
        checkpoint = CheckpointManager.get_checkpoint(source_name)
        if checkpoint:
            etl_status[source_name] = {
                'last_run_status': checkpoint.get('last_run_status'),
                'last_success_at': checkpoint.get('last_success_at').isoformat() if checkpoint.get('last_success_at') else None,
                'records_processed': checkpoint.get('records_processed', 0)
            }
        else:
            etl_status[source_name] = {'last_run_status': 'never_run'}
    
    return {
        "status": "healthy" if db_connected else "unhealthy",
        "database_connected": db_connected,
        "etl_status": etl_status,
        "timestamp": datetime.utcnow().isoformat()
    }


@app.get("/data")
async def get_data(
    request: Request,
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(100, ge=1, le=1000, description="Records per page"),
    source_type: Optional[str] = Query(None, description="Filter by source type"),
    category: Optional[str] = Query(None, description="Filter by category"),
    search: Optional[str] = Query(None, description="Search in title/description")
):
    """
    Get normalized data with pagination and filtering
    
    Returns data with request metadata
    """
    start_time = request.state.start_time
    request_id = request.state.request_id
    
    try:
        with get_db() as db:
            # Build query
            query = db.query(NormalizedData)
            
            # Apply filters
            if source_type:
                query = query.filter(NormalizedData.source_type == source_type)
            
            if category:
                query = query.filter(NormalizedData.category == category)
            
            if search:
                query = query.filter(
                    (NormalizedData.title.ilike(f"%{search}%")) |
                    (NormalizedData.description.ilike(f"%{search}%"))
                )
            
            # Get total count
            total_count = query.count()
            
            # Apply pagination
            offset = (page - 1) * limit
            results = query.order_by(desc(NormalizedData.created_at)).offset(offset).limit(limit).all()
            
            # Format results
            data = [
                {
                    'id': r.id,
                    'source_type': r.source_type,
                    'source_id': r.source_id,
                    'title': r.title,
                    'description': r.description,
                    'category': r.category,
                    'value': r.value,
                    'timestamp': r.timestamp.isoformat() if r.timestamp else None,
                    'metadata': r.metadata_json,
                    'created_at': r.created_at.isoformat()
                }
                for r in results
            ]
            
            # Calculate API latency
            api_latency_ms = (time.time() - start_time) * 1000
            
            return APIResponse(
                success=True,
                data={
                    'records': data,
                    'pagination': {
                        'page': page,
                        'limit': limit,
                        'total_count': total_count,
                        'total_pages': (total_count + limit - 1) // limit
                    }
                },
                request_id=request_id,
                api_latency_ms=round(api_latency_ms, 2)
            ).dict()
            
    except Exception as e:
        logger.error(f"Error fetching data: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/stats")
async def get_stats(request: Request):
    """
    Get ETL statistics for all sources (P1.3)
    
    Returns summary of ETL runs including:
    - Records processed
    - Duration
    - Last success & failure timestamps
    - Run metadata
    """
    start_time = request.state.start_time
    request_id = request.state.request_id
    
    try:
        stats = []
        source_names = ['api_source', 'csv_source_1', 'rss_source']
        
        for source_name in source_names:
            checkpoint = CheckpointManager.get_checkpoint(source_name)
            
            if checkpoint:
                stat = ETLStats(
                    source_name=source_name,
                    records_processed=checkpoint.get('records_processed', 0),
                    last_success=checkpoint.get('last_success_at'),
                    last_failure=checkpoint.get('last_failure_at'),
                    last_run_status=checkpoint.get('last_run_status'),
                    duration_seconds=checkpoint.get('metadata', {}).get('duration_seconds')
                )
                stats.append(stat.dict())
        
        api_latency_ms = (time.time() - start_time) * 1000
        
        return APIResponse(
            success=True,
            data={'sources': stats},
            request_id=request_id,
            api_latency_ms=round(api_latency_ms, 2)
        ).dict()
        
    except Exception as e:
        logger.error(f"Error fetching stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler"""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": str(exc),
            "request_id": getattr(request.state, 'request_id', 'unknown')
        }
    )


if __name__ == "__main__":
    import uvicorn
    from core.config import get_settings
    
    settings = get_settings()
    uvicorn.run(
        "api.main:app",
        host=settings.APP_HOST,
        port=settings.APP_PORT,
        reload=True
    )