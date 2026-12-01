"""数据库引擎与会话（Session）管理。"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings

settings = get_settings()
db_url = settings.effective_database_url

# SQLite 用于桌面独立版与本地冒烟测试；正式在线服务使用 MySQL（DATABASE_URL 默认值）
connect_args = {}
if db_url.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(
    db_url,
    pool_pre_ping=True,
    connect_args=connect_args,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db():
    """FastAPI 依赖：每个请求一个数据库会话，用完即关。"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
