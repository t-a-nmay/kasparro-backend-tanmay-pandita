# Kasparro ETL System

Production-grade ETL pipeline with RESTful API, built with FastAPI, PostgreSQL, and Docker.

## 🎯 Features

### P0 - Foundation ✅
- **Multi-source Data Ingestion**: API, CSV, RSS feeds
- **Incremental Processing**: Checkpointing for efficient re-runs
- **FastAPI Backend**: `/data`, `/health`, `/stats` endpoints
- **Type Safety**: Pydantic validation throughout
- **Dockerized System**: One-command deployment
- **Test Coverage**: Unit and integration tests

### P1 - Growth Layer ✅
- **Three Data Sources**: API + 2 CSV files + RSS feed
- **Advanced Checkpointing**: Resume-on-failure logic
- **ETL Statistics**: Comprehensive run metadata
- **Clean Architecture**: Modular, maintainable codebase
- **Comprehensive Tests**: All scenarios covered

## 🚀 Quick Start

### Prerequisites
- Docker and Docker Compose
- Make (optional, but recommended)

### Setup

1. **Clone and configure**
```bash
git clone <your-repo>
cd kasparro-etl
cp .env.example .env
```

2. **Add your API key to `.env`**
```bash
API_KEY=your_actual_api_key_here
```

3. **Start the system**
```bash
make up
```

That's it! The system will:
- Start PostgreSQL database
- Build and run the application
- Initialize database tables
- Start API server on http://localhost:8000
- Run ETL pipeline automatically

### Usage

```bash
# View system health
make health

# View logs
make logs

# Run tests
make test

# Show recent data
make show-data

# Show ETL statistics
make show-stats

# Stop system
make down
```

## 📡 API Endpoints

### GET /health
Health check with database and ETL status

**Example:**
```bash
curl http://localhost:8000/health
```

**Response:**
```json
{
  "status": "healthy",
  "database_connected": true,
  "etl_status": {
    "api_source": {
      "last_run_status": "success",
      "records_processed": 1500
    }
  },
  "timestamp": "2024-12-24T10:30:00Z"
}
```

### GET /data
Retrieve normalized data with pagination and filtering

**Parameters:**
- `page` (int): Page number (default: 1)
- `limit` (int): Records per page (default: 100, max: 1000)
- `source_type` (str): Filter by source type
- `category` (str): Filter by category
- `search` (str): Search in title/description

**Example:**
```bash
curl "http://localhost:8000/data?page=1&limit=10&source_type=api"
```

**Response:**
```json
{
  "success": true,
  "data": {
    "records": [...],
    "pagination": {
      "page": 1,
      "limit": 10,
      "total_count": 1500,
      "total_pages": 150
    }
  },
  "request_id": "abc-123-def",
  "api_latency_ms": 45.2
}
```

### GET /stats
ETL statistics and run metadata

**Example:**
```bash
curl http://localhost:8000/stats
```

**Response:**
```json
{
  "success": true,
  "data": {
    "sources": [
      {
        "source_name": "api_source",
        "records_processed": 1500,
        "last_success": "2024-12-24T10:00:00Z",
        "last_failure": null,
        "last_run_status": "success",
        "duration_seconds": 45.5
      }
    ]
  }
}
```

## 🏗️ Architecture

```
kasparro-etl/
├── ingestion/          # ETL pipeline
│   └── sources/        # Data source implementations
│       ├── base.py     # Base class
│       ├── api_source.py
│       ├── csv_source.py
│       └── rss_source.py
├── api/                # FastAPI application
│   └── main.py
├── services/           # Core services
│   ├── database.py     # SQLAlchemy models
│   ├── etl_runner.py   # ETL orchestration
│   └── etl_scheduler.py
├── schemas/            # Pydantic models
│   └── normalized.py
├── core/               # Core utilities
│   ├── config.py       # Configuration
│   ├── logger.py
│   └── checkpoint.py   # Checkpoint manager
└── tests/              # Test suite
```

## 🗄️ Database Schema

### Normalized Data Table
```sql
CREATE TABLE normalized_data (
    id SERIAL PRIMARY KEY,
    source_type VARCHAR(50),
    source_id VARCHAR(255) UNIQUE,
    title VARCHAR(500),
    description TEXT,
    category VARCHAR(100),
    value FLOAT,
    timestamp TIMESTAMP,
    metadata_json JSON,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
);
```

### Checkpoint Table
```sql
CREATE TABLE etl_checkpoints (
    id SERIAL PRIMARY KEY,
    source_name VARCHAR(100) UNIQUE,
    last_processed_id VARCHAR(255),
    last_processed_timestamp TIMESTAMP,
    records_processed INTEGER,
    last_run_status VARCHAR(50),
    last_success_at TIMESTAMP,
    last_failure_at TIMESTAMP,
    metadata_json JSON,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
);
```

## 🧪 Testing

The system includes comprehensive tests:

```bash
# Run all tests with coverage
make test

# Run specific test file
docker-compose exec app pytest tests/test_etl.py -v

# Run tests without coverage
make test-simple
```

**Test Coverage:**
- ✅ ETL transformations
- ✅ Data validation (Pydantic)
- ✅ Incremental ingestion
- ✅ Failure scenarios
- ✅ Schema mismatches
- ✅ API endpoints
- ✅ Checkpoint recovery

## 🔄 ETL Pipeline

### Data Flow
1. **Extract**: Pull data from sources (API/CSV/RSS)
2. **Transform**: Normalize to unified schema with validation
3. **Load**: Insert/update in PostgreSQL
4. **Checkpoint**: Save progress for incremental runs

### Incremental Ingestion
- Each source maintains a checkpoint
- Tracks last processed ID/timestamp
- Resumes from last checkpoint on restart
- Idempotent writes prevent duplicates

### Error Handling
- Automatic retry with exponential backoff
- Failed records logged but don't stop pipeline
- Checkpoint saved only on success
- Recovery from last known good state

## 📊 Data Sources

### 1. API Source
- Paginated data fetching
- Bearer token authentication
- Rate limiting
- Incremental updates via timestamp

### 2. CSV Sources
- Flexible column mapping
- Header normalization
- Row-level checkpointing
- Type coercion (currency, dates)

### 3. RSS Feed
- Feed parsing with feedparser
- Duplicate detection
- Timestamp-based filtering
- Category extraction

## 🐳 Docker Commands

```bash
# Start services
make up

# Stop services
make down

# View logs
make logs

# Rebuild images
make build

# Clean everything (including volumes)
make clean

# Run ETL manually
make run-etl

# Access database shell
make db-shell
```

## ☁️ Cloud Deployment

### AWS Deployment (Example)

1. **Push Docker image to ECR**
```bash
aws ecr create-repository --repository-name kasparro-etl
docker tag kasparro-etl:latest <account>.dkr.ecr.us-east-1.amazonaws.com/kasparro-etl:latest
docker push <account>.dkr.ecr.us-east-1.amazonaws.com/kasparro-etl:latest
```

2. **Deploy to ECS/Fargate**
- Create ECS cluster
- Create task definition with ECR image
- Deploy service with RDS PostgreSQL
- Configure environment variables

3. **Setup Scheduled ETL**
- Create EventBridge rule (cron schedule)
- Target: ECS task
- Configure CloudWatch logs

### Environment Variables for Cloud
```bash
POSTGRES_HOST=your-rds-endpoint.amazonaws.com
POSTGRES_USER=admin
POSTGRES_PASSWORD=your-secure-password
API_KEY=your-api-key
```

## 🔐 Security

- ✅ No hardcoded credentials
- ✅ Environment-based configuration
- ✅ Secure API key handling
- ✅ SQL injection prevention (SQLAlchemy ORM)
- ✅ Input validation (Pydantic)

## 📈 Monitoring

- Request IDs for tracing
- API latency metrics
- ETL run metadata
- Database connection monitoring
- Structured logging

## 🛠️ Development

### Adding a New Data Source

1. Create source class in `ingestion/sources/`
```python
from ingestion.sources.base import BaseDataSource

class MySource(BaseDataSource):
    def extract(self, checkpoint):
        # Implement extraction
        pass
    
    def transform(self, raw_records):
        # Implement transformation
        pass
```

2. Register in `services/etl_scheduler.py`
```python
my_source = MySource('my_source', config)
sources.append(my_source)
```

3. Add tests in `tests/`

## 📝 Design Decisions

### Why FastAPI?
- High performance (async support)
- Automatic OpenAPI docs
- Built-in validation
- Modern Python features

### Why PostgreSQL?
- ACID compliance
- JSON support for metadata
- Robust for production
- Wide cloud support

### Why Checkpoint Pattern?
- Enables incremental processing
- Reduces resource usage
- Fault tolerance
- Easy to resume after failures

### Why Unified Schema?
- Simplifies downstream analytics
- Enables cross-source queries
- Consistent data types
- Metadata flexibility

## 🐛 Troubleshooting

### Database connection fails
```bash
# Check if database is running
docker-compose ps

# View database logs
make logs-db

# Restart services
make restart
```

### ETL not running
```bash
# Check application logs
make logs

# Run ETL manually
make run-etl

# Check checkpoints
make db-shell
SELECT * FROM etl_checkpoints;
```

### Tests failing
```bash
# Ensure services are up
make up

# Run specific test
docker-compose exec app pytest tests/test_api.py::TestHealthEndpoint -v
```

## 📚 Next Steps (P2)

Potential enhancements:
- Schema drift detection
- Rate limiting with exponential backoff
- Prometheus metrics
- Anomaly detection
- GitHub Actions CI/CD
- Advanced observability

## 🤝 Contributing

1. Fork the repository
2. Create feature branch
3. Add tests for new features
4. Ensure all tests pass
5. Submit pull request

## 📄 License

MIT License

---

**Built with ❤️ for Kasparro**