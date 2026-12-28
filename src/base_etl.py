"""Abstract ETL template and custom exceptions."""
import logging
import time
from abc import ABC, abstractmethod


class DatabaseConnectionError(Exception):
    """Raised when MySQL cannot be reached or settings are missing."""


class TransformationError(Exception):
    """Raised when data cannot be transformed."""


class BaseETL(ABC):
    """Runs extract, transform and load, and logs metrics for the job."""

    def __init__(self, db):
        self.db = db
        self.logger = logging.getLogger(type(self).__name__)
        self.cleaned = 0
        self.errors = 0

    @abstractmethod
    def extract(self):
        """Return source rows."""

    @abstractmethod
    def transform(self, rows):
        """Return rows ready for loading."""

    @abstractmethod
    def load(self, rows):
        """Write rows to the warehouse and return the number written."""

    def run(self):
        start = time.perf_counter()
        self.cleaned = self.errors = 0
        try:
            source = self.extract()
            self.logger.info("Rows extracted: %d", len(source))
            try:
                rows = self.transform(source)
            except (KeyError, ValueError, TypeError, AttributeError, ArithmeticError) as exc:
                raise TransformationError(f"{type(self).__name__}: {exc!r}") from exc
            loaded = self.load(rows)
        except Exception:
            self.logger.exception("Job failed after %.2fs", time.perf_counter() - start)
            raise
        self.logger.info(
            "Rows cleaned: %d | Rows loaded: %d | Errors: %d | Runtime: %.2fs",
            self.cleaned, loaded, self.errors, time.perf_counter() - start,
        )
        return {"extracted": len(source), "cleaned": self.cleaned,
                "loaded": loaded, "errors": self.errors}
