"""幂等增量表结构检查：保证线上已有 MySQL 库无损升级。"""
import logging

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

logger = logging.getLogger(__name__)


def ensure_schema(engine: Engine) -> None:
    """检查已有表是否缺少新增列；缺失时通过 ALTER TABLE 幂等补齐。"""
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    if "sessions" not in tables:
        return

    cols = {c["name"] for c in inspector.get_columns("sessions")}
    is_sqlite = engine.dialect.name == "sqlite"

    with engine.begin() as conn:
        if "user_id" not in cols:
            col_type = "INTEGER NULL" if is_sqlite else "BIGINT NULL"
            logger.info("迁移：为 sessions 表新增 user_id 列")
            conn.execute(text(f"ALTER TABLE sessions ADD COLUMN user_id {col_type}"))
            try:
                conn.execute(text("CREATE INDEX ix_sessions_user_id ON sessions (user_id)"))
            except Exception:  # noqa: BLE001
                pass
        if "title" not in cols:
            logger.info("迁移：为 sessions 表新增 title 列")
            conn.execute(
                text("ALTER TABLE sessions ADD COLUMN title VARCHAR(80) NOT NULL DEFAULT ''")
            )
