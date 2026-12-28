"""Connection pooling, transactions and cursor handling."""
import os
from contextlib import contextmanager
from pathlib import Path

import mysql.connector
from dotenv import load_dotenv
from mysql.connector import pooling

from .base_etl import DatabaseConnectionError


class DatabaseManager:
    """Keeps credentials private and provides safe cursors for both databases."""

    def __init__(self, env_path=None):
        load_dotenv(env_path or Path(__file__).resolve().parents[1] / ".env")
        try:
            self.__config = {
                "host": os.getenv("DB_HOST", "localhost"),
                "port": int(os.getenv("DB_PORT", "3306")),
                "user": os.environ["DB_USER"],
                "password": os.environ["DB_PASSWORD"],
            }
        except (KeyError, ValueError) as exc:
            raise DatabaseConnectionError(f"Check your .env file: {exc}") from exc
        self.__databases = {
            "oltp": os.getenv("OLTP_DB", "novamart_oltp"),
            "dw": os.getenv("DW_DB", "novamart_dw"),
        }
        self.__pools = {}

    def __pool(self, name):
        if name not in self.__pools:
            self.__pools[name] = pooling.MySQLConnectionPool(
                pool_name=f"novamart_{name}", pool_size=3,
                database=self.__databases[name], **self.__config,
            )
        return self.__pools[name]

    @contextmanager
    def cursor(self, name):
        """One transaction: commit on success, roll back on any error."""
        try:
            connection = self.__pool(name).get_connection()
        except mysql.connector.Error as exc:
            raise DatabaseConnectionError(f"Cannot connect to {name}: {exc}") from exc
        cursor = None
        try:
            cursor = connection.cursor(dictionary=True)
            yield cursor
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            if cursor:
                cursor.close()
            connection.close()  # returns the connection to the pool

    def fetch_all(self, name, sql):
        with self.cursor(name) as cursor:
            cursor.execute(sql)
            return cursor.fetchall()

    def execute_many(self, name, sql, rows):
        if rows:
            with self.cursor(name) as cursor:
                cursor.executemany(sql, rows)
        return len(rows)
