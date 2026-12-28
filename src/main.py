"""Run the whole pipeline: python -m src.main"""
import logging
import sys
import time
from pathlib import Path

from .base_etl import DatabaseConnectionError, TransformationError
from .db_manager import DatabaseManager
from .dimension_etl import CustomerETL, DateETL, ProductETL, StoreETL
from .fact_etl import SalesETL

LOG_FILE = Path(__file__).resolve().parents[1] / "logs" / "etl_run.log"
PIPELINE = (DateETL, CustomerETL, ProductETL, StoreETL, SalesETL)  # dimensions first


def configure_logging():
    LOG_FILE.parent.mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        handlers=[logging.FileHandler(LOG_FILE, mode="w", encoding="utf-8"),
                  logging.StreamHandler()],
    )


def main():
    configure_logging()
    logging.getLogger("mysql.connector").setLevel(logging.WARNING)
    logger = logging.getLogger("Pipeline")
    start = time.perf_counter()
    totals = {"extracted": 0, "cleaned": 0, "loaded": 0, "errors": 0}
    logger.info("ETL run started")
    try:
        db = DatabaseManager()
        for job in PIPELINE:
            for key, value in job(db).run().items():
                totals[key] += value
    except (DatabaseConnectionError, TransformationError) as exc:
        logger.error("ETL run FAILED: %s", exc)
        return 1
    except Exception:
        logger.exception("ETL run FAILED with an unexpected error")
        return 1
    logger.info("Totals: extracted=%(extracted)d cleaned=%(cleaned)d "
                "loaded=%(loaded)d errors=%(errors)d", totals)
    logger.info("ETL run %s in %.2fs",
                "SUCCEEDED" if not totals["errors"] else "COMPLETED WITH ERRORS",
                time.perf_counter() - start)
    return 0


if __name__ == "__main__":
    sys.exit(main())
