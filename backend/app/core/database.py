import threading
from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


class Base(DeclarativeBase):
    pass


def _build_engine(database_url: str):
    connect_args = {}
    if database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    engine = create_engine(database_url, connect_args=connect_args, future=True)

    if database_url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


settings = get_settings()
engine = _build_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

_demo_db_initialized = False
_demo_db_init_lock = threading.Lock()


def ensure_demo_db_initialized() -> None:
    """Lazily create schema and seed synthetic demo data on ephemeral Vercel SQLite.

    Vercel Python serverless invocations may not trigger ASGI lifespan events on every
    runtime adapter; running this lazily inside get_db (and in lifespan) guarantees the
    /tmp SQLite database exists before the first query.
    """
    global _demo_db_initialized
    if _demo_db_initialized:
        return
    current_settings = get_settings()
    if not (current_settings.auto_init_demo_db and current_settings.database_url.startswith("sqlite")):
        _demo_db_initialized = True
        return

    with _demo_db_init_lock:
        if _demo_db_initialized:
            return
        # Ensure all model classes are registered on Base.metadata before create_all.
        import app.db_models  # noqa: F401
        from app.seed import seed_demo_data

        Base.metadata.create_all(bind=engine)
        with SessionLocal() as db:
            seed_demo_data(db)
        _demo_db_initialized = True


def get_db() -> Generator[Session, None, None]:
    ensure_demo_db_initialized()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
