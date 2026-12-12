'''SQLite persistence for response validation outcomes.'''

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any


class OutcomeStore:
    '''Small wrapper around a sqlite table of validation outcomes.'''

    def __init__(self, db_path: str | Path) -> None:
        self.path = Path(db_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.path)
        self.connection.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        self.connection.execute(
            '''
            CREATE TABLE IF NOT EXISTS outcomes (
                line_no INTEGER PRIMARY KEY,
                status TEXT NOT NULL CHECK (status IN ('valid', 'invalid')),
                errors TEXT NOT NULL,
                payload TEXT NOT NULL
            )
            '''
        )
        self.connection.commit()

    def record(self, line_no: int, status: str, errors: list[str], payload: Any) -> None:
        if status not in {'valid', 'invalid'}:
            raise ValueError(f'unsupported status: {status}')
        self.connection.execute(
            '''
            INSERT INTO outcomes (line_no, status, errors, payload)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(line_no) DO UPDATE SET
                status = excluded.status,
                errors = excluded.errors,
                payload = excluded.payload
            ''',
            (
                line_no,
                status,
                json.dumps(errors, ensure_ascii=False),
                json.dumps(payload, ensure_ascii=False, sort_keys=True),
            ),
        )

    def commit(self) -> None:
        self.connection.commit()

    def counts(self) -> dict[str, int]:
        rows = self.connection.execute(
            'SELECT status, COUNT(*) AS total FROM outcomes GROUP BY status'
        ).fetchall()
        result = {'valid': 0, 'invalid': 0}
        for row in rows:
            result[row['status']] = row['total']
        return result

    def close(self) -> None:
        self.connection.close()
