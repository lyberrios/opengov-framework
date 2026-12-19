import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

from opengov.pipeline.models import RejectedRecord
from opengov.schemas.base import PublicRecord
from opengov.schemas.registry import validate_record


class SQLiteStorage:
    """Provide persistent storage for unified public data."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)

        # Create the database directory if it does not exist.
        self.db_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.initialize()

    def _connect(self) -> sqlite3.Connection:
        """Create a database connection."""

        connection = sqlite3.connect(self.db_path)

        # Allow rows to be accessed by column name.
        connection.row_factory = sqlite3.Row

        return connection

    def initialize(self) -> None:
        """Initialize the database schema."""

        with closing(self._connect()) as connection, connection:
            # Create the unified public records table.
            connection.execute(
                """
                    CREATE TABLE IF NOT EXISTS public_records (
                        id TEXT PRIMARY KEY NOT NULL,
                        domain TEXT NOT NULL,
                        external_id TEXT,
                        title TEXT NOT NULL,
                        description TEXT,
                        organization TEXT NOT NULL,
                        location TEXT,
                        record_date TEXT,
                        source_id TEXT NOT NULL,
                        source_json TEXT NOT NULL,
                        quality_score REAL CHECK (
                            quality_score BETWEEN 0 AND 1
                        ),
                        payload_json TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    )
                    """
            )

            # Create the rejected records audit table.
            connection.execute(
                """
                    CREATE TABLE IF NOT EXISTS rejected_records (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        source_id TEXT NOT NULL,
                        row_number INTEGER NOT NULL,
                        raw_record_json TEXT NOT NULL,
                        error TEXT NOT NULL,
                        error_type TEXT NOT NULL,
                        rejected_at TEXT NOT NULL
                    )
                    """
            )

            # Create indexes for frequently queried fields.
            connection.execute(
                """
                    CREATE INDEX IF NOT EXISTS
                        idx_public_records_domain
                    ON public_records(domain)
                    """
            )

            connection.execute(
                """
                    CREATE INDEX IF NOT EXISTS
                        idx_public_records_source
                    ON public_records(source_id)
                    """
            )

            connection.execute(
                """
                    CREATE INDEX IF NOT EXISTS
                        idx_rejected_records_source
                    ON rejected_records(source_id)
                    """
            )

    def save_records(
        self,
        records: list[PublicRecord],
    ) -> None:
        """Insert or update validated public records."""

        if not records:
            return

        timestamp = datetime.now(UTC).isoformat()

        rows = []

        for record in records:
            # Convert the validated model into JSON-compatible values.
            data = record.model_dump(mode="json")

            rows.append(
                (
                    data["id"],
                    data["domain"],
                    data["external_id"],
                    data["title"],
                    data["description"],
                    data["organization"],
                    data["location"],
                    data["record_date"],
                    record.source.source_id,
                    json.dumps(
                        data["source"],
                        ensure_ascii=False,
                    ),
                    data["quality_score"],
                    json.dumps(
                        data["payload"],
                        ensure_ascii=False,
                    ),
                    timestamp,
                    timestamp,
                )
            )

        # Persist the complete batch in a single transaction.
        with closing(self._connect()) as connection, connection:
            connection.executemany(
                """
                    INSERT INTO public_records (
                        id,
                        domain,
                        external_id,
                        title,
                        description,
                        organization,
                        location,
                        record_date,
                        source_id,
                        source_json,
                        quality_score,
                        payload_json,
                        created_at,
                        updated_at
                    )
                    VALUES (
                        ?, ?, ?, ?, ?, ?, ?,
                        ?, ?, ?, ?, ?, ?, ?
                    )
                    ON CONFLICT(id) DO UPDATE SET
                        domain = excluded.domain,
                        external_id = excluded.external_id,
                        title = excluded.title,
                        description = excluded.description,
                        organization = excluded.organization,
                        location = excluded.location,
                        record_date = excluded.record_date,
                        source_id = excluded.source_id,
                        source_json = excluded.source_json,
                        quality_score = excluded.quality_score,
                        payload_json = excluded.payload_json,
                        updated_at = excluded.updated_at
                    """,
                rows,
            )

    def save_rejected_records(
        self,
        records: list[RejectedRecord],
    ) -> None:
        """Persist rejected records for auditing and diagnostics."""

        if not records:
            return

        rows = []

        for record in records:
            # Serialize original data while preserving its content.
            rows.append(
                (
                    record.source_id,
                    record.row_number,
                    json.dumps(
                        record.raw_record,
                        ensure_ascii=False,
                        default=str,
                    ),
                    record.error,
                    record.error_type,
                    record.rejected_at.isoformat(),
                )
            )

        # Store rejected records in a single transaction.
        with closing(self._connect()) as connection, connection:
            connection.executemany(
                """
                    INSERT INTO rejected_records (
                        source_id,
                        row_number,
                        raw_record_json,
                        error,
                        error_type,
                        rejected_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                rows,
            )

    @staticmethod
    def _row_to_record(row: sqlite3.Row) -> PublicRecord:
        """Reconstruct a validated public record from a database row."""

        data = {
            "id": row["id"],
            "domain": row["domain"],
            "external_id": row["external_id"],
            "title": row["title"],
            "description": row["description"],
            "organization": row["organization"],
            "location": row["location"],
            "record_date": row["record_date"],
            "source": json.loads(row["source_json"]),
            "quality_score": row["quality_score"],
            "payload": json.loads(row["payload_json"]),
        }

        # Restore the common schema and domain-specific data types.
        return validate_record(data)

    def get_records(
        self,
        domain: str | None = None,
        source_id: str | None = None,
    ) -> list[PublicRecord]:
        """Retrieve public records using optional filters."""

        query = "SELECT * FROM public_records WHERE 1 = 1"
        parameters: list[str] = []

        # Apply domain filtering when requested.
        if domain is not None:
            query += " AND domain = ?"
            parameters.append(domain)

        # Apply source filtering when requested.
        if source_id is not None:
            query += " AND source_id = ?"
            parameters.append(source_id)

        query += " ORDER BY created_at, id"

        with closing(self._connect()) as connection:
            rows = connection.execute(
                query,
                parameters,
            ).fetchall()

        return [self._row_to_record(row) for row in rows]

    def get_record_by_id(
        self,
        record_id: UUID | str,
    ) -> PublicRecord | None:
        """Retrieve a single public record by its identifier."""

        with closing(self._connect()) as connection:
            row = connection.execute(
                """
                SELECT *
                FROM public_records
                WHERE id = ?
                """,
                (str(record_id),),
            ).fetchone()

        if row is None:
            return None

        return self._row_to_record(row)

    def get_rejected_records(
        self,
        source_id: str | None = None,
    ) -> list[RejectedRecord]:
        """Retrieve rejection events for auditing."""

        query = "SELECT * FROM rejected_records"
        parameters: list[str] = []

        if source_id is not None:
            query += " WHERE source_id = ?"
            parameters.append(source_id)

        query += " ORDER BY rejected_at, id"

        with closing(self._connect()) as connection:
            rows = connection.execute(
                query,
                parameters,
            ).fetchall()

        # Reconstruct rejected records from stored audit data.
        return [
            RejectedRecord(
                row_number=row["row_number"],
                raw_record=json.loads(row["raw_record_json"]),
                error=row["error"],
                source_id=row["source_id"],
                error_type=row["error_type"],
                rejected_at=datetime.fromisoformat(row["rejected_at"]),
            )
            for row in rows
        ]

    def get_statistics(self) -> dict[str, Any]:
        """Calculate statistics for persisted public data."""

        with closing(self._connect()) as connection:
            public_stats = connection.execute(
                """
                SELECT
                    COUNT(*) AS accepted_count,
                    AVG(quality_score) AS average_quality
                FROM public_records
                """
            ).fetchone()

            rejected_stats = connection.execute(
                """
                SELECT COUNT(*) AS rejected_count
                FROM rejected_records
                """
            ).fetchone()

        return {
            "accepted_count": public_stats["accepted_count"],
            "rejected_count": rejected_stats["rejected_count"],
            "average_quality": public_stats["average_quality"],
        }
