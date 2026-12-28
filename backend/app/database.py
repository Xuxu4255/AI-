from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import settings

engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False)

#测试用途，当测试时会新建SQLite连接，每当 SQLAlchemy 建立一条新的 SQLite 连接，就让 SQLite 在这条连接上检查外键。
if engine.dialect.name == "sqlite":
    @event.listens_for(engine, "connect")
    def enable_sqlite_foreign_keys(connection, _record):
        connection.execute("PRAGMA foreign_keys=ON")

# 为使用 Depends(get_db) 的接口提供数据库 Session
# 数据库会话生命周期
def get_db():
    db = SessionLocal() #Session实例

    try:
        yield db

    finally:
        db.close()

# 数据库模型共同的基类
class Base(DeclarativeBase):
    pass
