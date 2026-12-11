from datetime import UTC, datetime

from fastapi import Request
from sqlalchemy import URL, create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import DB_FILE

engine = create_engine(URL.create("sqlite", database=str(DB_FILE)), connect_args={"timeout": 15})
SessionLocal = sessionmaker(engine, expire_on_commit=False)

class Base(DeclarativeBase):
    pass

def now():
    return datetime.now(UTC).replace(tzinfo=None)

def iso(value):
    return value.isoformat(timespec="seconds") + "Z" if value else None

@event.listens_for(engine, "connect")
def sqlite_settings(connection, _):
    connection.execute("PRAGMA foreign_keys=ON")
    connection.execute("PRAGMA busy_timeout=15000")
    connection.execute("PRAGMA journal_mode=WAL")

def begin_write(db: Session):
    # Serialize read/validate/write transitions across requests and workers.
    db.execute(text("BEGIN IMMEDIATE"))

def get_db(request: Request):
    with SessionLocal() as db:
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            begin_write(db)
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
