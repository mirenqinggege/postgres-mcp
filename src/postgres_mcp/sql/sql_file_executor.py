"""SQL file executor for running migration scripts."""

import logging
import os
from typing import Tuple

import pglast
from pglast.ast import RawStmt

from .sql_driver import DbConnPool
from .sql_driver import SqlDriver

logger = logging.getLogger(__name__)


class SqlFileExecutor:
    """Execute SQL files containing migration scripts."""

    def __init__(self, sql_driver: SqlDriver):
        self.sql_driver = sql_driver

    def parse_sql_statements(self, content: str) -> list[str]:
        """Parse SQL content into individual statements using pglast.

        Args:
            content: SQL file content

        Returns:
            List of SQL statement strings
        """
        try:
            parsed = pglast.parse_sql(content)
            statements = []

            for stmt in parsed:
                if isinstance(stmt, RawStmt):
                    # Get the original SQL text from the statement location
                    # stmt.stmt_location and stmt.stmt_len indicate position in source
                    start = stmt.stmt_location if stmt.stmt_location is not None else 0
                    end = start + stmt.stmt_len if stmt.stmt_len is not None else len(content)

                    # Extract the statement from original content
                    stmt_text = content[start:end].strip()
                    if stmt_text:
                        statements.append(stmt_text)

            return statements
        except pglast.parser.ParseError as e:
            raise ValueError(f"SQL parse error: {e}") from e

    async def execute_file(self, file_path: str) -> Tuple[bool, str, int]:
        """Execute a SQL file as a single transaction.

        Args:
            file_path: Absolute path to SQL file

        Returns:
            Tuple of (success, message, statements_count)
        """
        # Validate path is absolute
        if not os.path.isabs(file_path):
            return False, f"Absolute path required: {file_path}", 0

        # Validate file exists
        if not os.path.exists(file_path):
            return False, f"File not found: {file_path}", 0

        # Read file content
        try:
            with open(file_path, encoding="utf-8") as f:
                content = f.read()
        except Exception as e:
            return False, f"Failed to read file: {e}", 0

        # Parse SQL statements
        try:
            statements = self.parse_sql_statements(content)
        except ValueError as e:
            return False, str(e), 0

        # Check if empty
        if not statements:
            return True, "SQL file is empty, no statements executed", 0

        # Get connection pool
        conn_pool = self.sql_driver.conn
        if conn_pool is None or not isinstance(conn_pool, DbConnPool):
            return False, "Database connection not established", 0

        # Execute in transaction
        pool = await conn_pool.pool_connect()
        async with pool.connection() as conn:
            async with conn.cursor() as cursor:
                try:
                    # Start transaction
                    await cursor.execute("BEGIN")

                    # Execute each statement
                    for i, stmt in enumerate(statements, 1):
                        try:
                            await cursor.execute(stmt)  # type: ignore[arg-type]
                        except Exception as e:
                            # Get statement preview (truncate if too long)
                            stmt_preview = stmt[:100] + "..." if len(stmt) > 100 else stmt

                            # Rollback and return error details
                            await conn.rollback()
                            return (
                                False,
                                (
                                    f"SQL file execution failed\n\n"
                                    f"Failed statement (#{i}):\n"
                                    f"{stmt_preview}\n\n"
                                    f"Error:\n"
                                    f"{e}\n\n"
                                    f"All changes have been rolled back"
                                ),
                                i - 1,
                            )

                    # Commit transaction
                    await conn.commit()
                    return True, f"SQL file executed successfully, {len(statements)} statements processed", len(statements)

                except Exception as e:
                    # Unexpected error during transaction management
                    try:
                        await conn.rollback()
                    except Exception:
                        pass
                    return False, f"Transaction execution failed: {e}", 0
