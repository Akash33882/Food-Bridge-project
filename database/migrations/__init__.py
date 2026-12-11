
from backend.config import DEFAULT_CATEGORIES, WEIGHTS
from backend.database import Base, SessionLocal, begin_write, engine
from backend.models import Role, Setting

def migrate():
    with engine.begin() as connection:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        version = connection.exec_driver_sql("PRAGMA user_version").scalar_one()
        if version > 1:
            raise RuntimeError("Database was created by a newer version of Food Bridge.")
        if version == 0:
            Base.metadata.create_all(connection)
            connection.exec_driver_sql("PRAGMA user_version=1")
    with SessionLocal() as db:
        begin_write(db)
        for name in ("donor", "ngo", "volunteer", "admin"):
            if db.get(Role, name) is None:
                db.add(Role(name=name))
        for key, value in {
            "categories": DEFAULT_CATEGORIES, "matching_weights": WEIGHTS, "co2_factor": 2.5,
            "announcement": "", "expiry_warning_minutes": 60,
        }.items():
            if db.get(Setting, key) is None:
                db.add(Setting(key=key, value=value))
        db.commit()
