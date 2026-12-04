"""Verify all SQLAlchemy models compile cleanly to PostgreSQL DDL."""

from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable

from backend.app.core.database import Base
import backend.app.models  # noqa: F401


def test_models_compile_for_postgresql_dialect() -> None:
    dialect = postgresql.dialect()
    table_names = set(Base.metadata.tables.keys())
    assert {
        "organizations",
        "users",
        "projects",
        "repositories",
        "analysis_runs",
        "audit_logs",
        "source_files",
        "code_symbols",
        "endpoints",
        "services",
        "dependencies",
        "journeys",
        "journey_steps",
        "change_analyses",
        "findings",
        "contract_tests",
        "simulation_runs",
    }.issubset(table_names)

    for table in Base.metadata.sorted_tables:
        ddl = str(CreateTable(table).compile(dialect=dialect))
        assert "CREATE TABLE" in ddl
        assert "UUID" in ddl
        for index in table.indexes:
            idx_ddl = str(CreateIndex(index).compile(dialect=dialect))
            assert "CREATE" in idx_ddl
