"""
ETL Scheduler - Runs ETL pipeline on a schedule
"""
import time
import logging
import argparse
from datetime import datetime
from services.etl_runner import ETLRunner
from ingestion.sources.api_source import APISource
from ingestion.sources.csv_source import CSVSource
from ingestion.sources.rss_source import RSSSource
from core.config import get_settings

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

settings = get_settings()


def setup_sources():
    """Configure data sources"""
    sources = []
    
    # API Source
    try:
        api_source = APISource(
            source_name='api_source',
            api_url=settings.API_BASE_URL,
            api_key=settings.API_KEY
        )
        sources.append(api_source)
        logger.info("API source configured")
    except Exception as e:
        logger.error(f"Failed to configure API source: {e}")
    
    # CSV Sources
    csv_files = [
        'data/sample.csv',
        'data/sample2.csv'
    ]
    
    for i, csv_file in enumerate(csv_files, 1):
        try:
            csv_source = CSVSource(
                source_name=f'csv_source_{i}',
                file_path=csv_file
            )
            sources.append(csv_source)
            logger.info(f"CSV source {i} configured: {csv_file}")
        except FileNotFoundError:
            logger.warning(f"CSV file not found: {csv_file}")
        except Exception as e:
            logger.error(f"Failed to configure CSV source {i}: {e}")
    
    # RSS Source
    try:
        rss_source = RSSSource(
            source_name='rss_source',
            feed_url='https://rss.nytimes.com/services/xml/rss/nyt/Technology.xml'
        )
        sources.append(rss_source)
        logger.info("RSS source configured")
    except Exception as e:
        logger.error(f"Failed to configure RSS source: {e}")
    
    return sources


def run_etl_once():
    """Run ETL pipeline once"""
    logger.info("=" * 60)
    logger.info("Starting ETL run")
    logger.info(f"Timestamp: {datetime.utcnow().isoformat()}")
    logger.info("=" * 60)
    
    sources = setup_sources()
    
    if not sources:
        logger.error("No sources configured!")
        return
    
    runner = ETLRunner(sources)
    results = runner.run_all()
    
    logger.info("=" * 60)
    logger.info("ETL run completed")
    logger.info("Results:")
    for source_name, result in results.items():
        if result.get('success'):
            logger.info(
                f"  {source_name}: {result['records_processed']} records "
                f"in {result['duration_seconds']:.2f}s"
            )
        else:
            logger.error(f"  {source_name}: FAILED - {result.get('error')}")
    logger.info("=" * 60)


def run_etl_scheduler(interval_minutes: int = 60):
    """Run ETL pipeline on a schedule"""
    logger.info(f"ETL scheduler started (interval: {interval_minutes} minutes)")
    
    # Run immediately on startup
    try:
        run_etl_once()
    except Exception as e:
        logger.error(f"Initial ETL run failed: {e}")
    
    # Schedule subsequent runs
    while True:
        try:
            sleep_seconds = interval_minutes * 60
            logger.info(f"Sleeping for {interval_minutes} minutes...")
            time.sleep(sleep_seconds)
            
            run_etl_once()
            
        except KeyboardInterrupt:
            logger.info("ETL scheduler stopped by user")
            break
        except Exception as e:
            logger.error(f"ETL scheduler error: {e}")
            time.sleep(60)  # Wait a minute before retrying


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='ETL Scheduler')
    parser.add_argument(
        '--interval',
        type=int,
        default=60,
        help='Run interval in minutes (default: 60)'
    )
    parser.add_argument(
        '--once',
        action='store_true',
        help='Run once and exit'
    )
    
    args = parser.parse_args()
    
    if args.once:
        run_etl_once()
    else:
        run_etl_scheduler(args.interval)