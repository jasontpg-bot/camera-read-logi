"""SQLite persistence for gimbal walk visits."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Iterator


@dataclass(frozen=True)
class Area:
  id: int
  name: str
  active: bool


@dataclass(frozen=True)
class Leader:
  id: int
  name: str
  active: bool


@dataclass(frozen=True)
class Visit:
  id: int
  area_id: int
  area_name: str
  leader_id: int
  leader_name: str
  visited_at: date
  notes: str
  created_at: datetime


class Database:
  def __init__(self, db_path: Path) -> None:
    self.db_path = db_path
    self.db_path.parent.mkdir(parents=True, exist_ok=True)
    self._init_schema()

  @contextmanager
  def _connect(self) -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(self.db_path)
    conn.row_factory = sqlite3.Row
    try:
      yield conn
      conn.commit()
    finally:
      conn.close()

  def _init_schema(self) -> None:
    with self._connect() as conn:
      conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS areas (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          name TEXT NOT NULL UNIQUE,
          active INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS leaders (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          name TEXT NOT NULL UNIQUE,
          active INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS visits (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          area_id INTEGER NOT NULL REFERENCES areas(id),
          leader_id INTEGER NOT NULL REFERENCES leaders(id),
          visited_at TEXT NOT NULL,
          notes TEXT NOT NULL DEFAULT '',
          created_at TEXT NOT NULL DEFAULT (datetime('now')),
          UNIQUE(area_id, leader_id, visited_at)
        );

        CREATE INDEX IF NOT EXISTS idx_visits_visited_at ON visits(visited_at);
        CREATE INDEX IF NOT EXISTS idx_visits_leader ON visits(leader_id);
        CREATE INDEX IF NOT EXISTS idx_visits_area ON visits(area_id);
        """
      )

  def seed_if_empty(self, areas: list[str], leaders: list[str]) -> None:
    with self._connect() as conn:
      area_count = conn.execute("SELECT COUNT(*) FROM areas").fetchone()[0]
      leader_count = conn.execute("SELECT COUNT(*) FROM leaders").fetchone()[0]

      if area_count == 0:
        for name in areas:
          conn.execute("INSERT OR IGNORE INTO areas (name) VALUES (?)", (name,))

      if leader_count == 0:
        for name in leaders:
          conn.execute("INSERT OR IGNORE INTO leaders (name) VALUES (?)", (name,))

  def list_areas(self, active_only: bool = True) -> list[Area]:
    query = "SELECT id, name, active FROM areas"
    if active_only:
      query += " WHERE active = 1"
    query += " ORDER BY name COLLATE NOCASE"
    with self._connect() as conn:
      rows = conn.execute(query).fetchall()
    return [Area(id=r["id"], name=r["name"], active=bool(r["active"])) for r in rows]

  def list_leaders(self, active_only: bool = True) -> list[Leader]:
    query = "SELECT id, name, active FROM leaders"
    if active_only:
      query += " WHERE active = 1"
    query += " ORDER BY name COLLATE NOCASE"
    with self._connect() as conn:
      rows = conn.execute(query).fetchall()
    return [Leader(id=r["id"], name=r["name"], active=bool(r["active"])) for r in rows]

  def add_area(self, name: str) -> None:
    with self._connect() as conn:
      conn.execute("INSERT INTO areas (name) VALUES (?)", (name.strip(),))

  def add_leader(self, name: str) -> None:
    with self._connect() as conn:
      conn.execute("INSERT INTO leaders (name) VALUES (?)", (name.strip(),))

  def record_visit(
    self,
    area_id: int,
    leader_id: int,
    visited_at: date,
    notes: str = "",
  ) -> int:
    with self._connect() as conn:
      cursor = conn.execute(
        """
        INSERT INTO visits (area_id, leader_id, visited_at, notes)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(area_id, leader_id, visited_at) DO UPDATE SET
          notes = excluded.notes
        """,
        (area_id, leader_id, visited_at.isoformat(), notes.strip()),
      )
      if cursor.lastrowid:
        return cursor.lastrowid
      row = conn.execute(
        """
        SELECT id FROM visits
        WHERE area_id = ? AND leader_id = ? AND visited_at = ?
        """,
        (area_id, leader_id, visited_at.isoformat()),
      ).fetchone()
      return int(row["id"])

  def list_visits(
    self,
    leader_id: int | None = None,
    area_id: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    limit: int | None = None,
  ) -> list[Visit]:
    clauses: list[str] = []
    params: list[object] = []

    if leader_id is not None:
      clauses.append("v.leader_id = ?")
      params.append(leader_id)
    if area_id is not None:
      clauses.append("v.area_id = ?")
      params.append(area_id)
    if start_date is not None:
      clauses.append("v.visited_at >= ?")
      params.append(start_date.isoformat())
    if end_date is not None:
      clauses.append("v.visited_at <= ?")
      params.append(end_date.isoformat())

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    limit_clause = f"LIMIT {int(limit)}" if limit else ""

    query = f"""
      SELECT
        v.id,
        v.area_id,
        a.name AS area_name,
        v.leader_id,
        l.name AS leader_name,
        v.visited_at,
        v.notes,
        v.created_at
      FROM visits v
      JOIN areas a ON a.id = v.area_id
      JOIN leaders l ON l.id = v.leader_id
      {where}
      ORDER BY v.visited_at DESC, v.id DESC
      {limit_clause}
    """

    with self._connect() as conn:
      rows = conn.execute(query, params).fetchall()

    visits: list[Visit] = []
    for row in rows:
      visits.append(
        Visit(
          id=row["id"],
          area_id=row["area_id"],
          area_name=row["area_name"],
          leader_id=row["leader_id"],
          leader_name=row["leader_name"],
          visited_at=date.fromisoformat(row["visited_at"]),
          notes=row["notes"] or "",
          created_at=datetime.fromisoformat(row["created_at"]),
        )
      )
    return visits

  def visits_per_week(self, weeks: int = 12) -> list[dict[str, object]]:
    query = """
      SELECT
        strftime('%Y-W%W', visited_at) AS week_label,
        MIN(date(visited_at, 'weekday 0', '-6 days')) AS week_start,
        COUNT(*) AS visit_count
      FROM visits
      WHERE visited_at >= date('now', ?)
      GROUP BY week_label
      ORDER BY week_start ASC
    """
    with self._connect() as conn:
      rows = conn.execute(query, (f"-{weeks * 7} days",)).fetchall()
    return [
      {
        "week_label": row["week_label"],
        "week_start": row["week_start"],
        "visit_count": row["visit_count"],
      }
      for row in rows
    ]

  def visits_per_area(self) -> list[dict[str, object]]:
    query = """
      SELECT a.name AS area_name, COUNT(v.id) AS visit_count
      FROM areas a
      LEFT JOIN visits v ON v.area_id = a.id
      WHERE a.active = 1
      GROUP BY a.id, a.name
      ORDER BY visit_count DESC, a.name COLLATE NOCASE
    """
    with self._connect() as conn:
      rows = conn.execute(query).fetchall()
    return [{"area_name": row["area_name"], "visit_count": row["visit_count"]} for row in rows]

  def weekly_leader_summary(self, weeks: int = 8) -> list[dict[str, object]]:
    query = """
      SELECT
        l.name AS leader_name,
        strftime('%Y-W%W', v.visited_at) AS week_label,
        MIN(date(v.visited_at, 'weekday 0', '-6 days')) AS week_start,
        COUNT(*) AS visit_count
      FROM visits v
      JOIN leaders l ON l.id = v.leader_id
      WHERE v.visited_at >= date('now', ?)
      GROUP BY l.id, l.name, week_label
      ORDER BY week_start DESC, l.name COLLATE NOCASE
    """
    with self._connect() as conn:
      rows = conn.execute(query, (f"-{weeks * 7} days",)).fetchall()
    return [
      {
        "leader_name": row["leader_name"],
        "week_label": row["week_label"],
        "week_start": row["week_start"],
        "visit_count": row["visit_count"],
      }
      for row in rows
    ]
