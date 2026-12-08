import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker, declarative_base

load_dotenv()  # reads backend/.env if present

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./sevacoop.db")

# Python 3.14 has no psycopg2 wheels; use psycopg v3 for Supabase/Postgres.
if DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = "postgresql+psycopg://" + DATABASE_URL[len("postgresql://"):]
if DATABASE_URL.startswith("postgresql+") and "sslmode=" not in DATABASE_URL:
    DATABASE_URL += ("&" if "?" in DATABASE_URL else "?") + "sslmode=require"

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {},
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()

# Safe allowlisted column migrations for existing deployments (SQLite & PostgreSQL)
_COLUMN_MIGRATIONS = {
    "worker_profiles": [
        ("society_id", "INTEGER"),
        ("skill_level", "VARCHAR DEFAULT 'Certified'"),
        ("zone", "VARCHAR DEFAULT 'Central'"),
        ("gate_pass_code", "VARCHAR DEFAULT ''"),
    ],
    "bookings": [
        ("zone", "VARCHAR DEFAULT 'Central'"),
        ("checkin_otp", "VARCHAR DEFAULT ''"),
        ("checkout_otp", "VARCHAR DEFAULT ''"),
        ("rejected_worker_ids", "VARCHAR DEFAULT ''"),
    ],
    "payments": [
        ("worker_wage", "FLOAT DEFAULT 0.0"),
        ("coop_fee", "FLOAT DEFAULT 0.0"),
        ("welfare_contribution", "FLOAT DEFAULT 0.0"),
    ],
    "ledger_entries": [
        ("prev_hash", "VARCHAR DEFAULT ''"),
        ("entry_hash", "VARCHAR DEFAULT ''"),
    ],
    "audit_logs": [
        ("prev_hash", "VARCHAR DEFAULT ''"),
        ("entry_hash", "VARCHAR DEFAULT ''"),
    ],
}


def ensure_schema_columns(target_engine=None):
    """Idempotently add newly introduced columns on pre-existing DB tables."""
    eng = target_engine or engine
    insp = inspect(eng)
    existing_tables = set(insp.get_table_names())
    is_pg = eng.dialect.name == "postgresql"
    with eng.begin() as conn:
        for table, cols in _COLUMN_MIGRATIONS.items():
            if table not in existing_tables:
                continue
            present = {c["name"] for c in insp.get_columns(table)}
            for col_name, col_def in cols:
                if col_name not in present:
                    if is_pg:
                        conn.execute(text(f'ALTER TABLE "{table}" ADD COLUMN IF NOT EXISTS "{col_name}" {col_def}'))
                    else:
                        conn.execute(text(f'ALTER TABLE "{table}" ADD COLUMN "{col_name}" {col_def}'))


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
