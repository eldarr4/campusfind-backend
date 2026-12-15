"""Write docs/schema.sql: the PostgreSQL DDL generated from app/models.py."""
from pathlib import Path

from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable

from app.db import Base
from app import models  # noqa: F401

out = ["-- CampusFind database schema (PostgreSQL).",
       "-- Generated from app/models.py by scripts/export_schema.py. The app creates these tables itself on startup.", ""]
for table in Base.metadata.sorted_tables:
    out.append(str(CreateTable(table).compile(dialect=postgresql.dialect())).strip() + ";")
    for index in sorted(table.indexes, key=lambda i: i.name):
        out.append(str(CreateIndex(index).compile(dialect=postgresql.dialect())).strip() + ";")
    out.append("")
Path(__file__).resolve().parent.parent.joinpath("docs", "schema.sql").write_text("\n".join(out))
print("Wrote docs/schema.sql")
