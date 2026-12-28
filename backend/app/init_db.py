"""Explicitly create the missing application tables."""

from sqlalchemy import select

from app.database import Base, SessionLocal, engine
from app.models import Category

#初始化一个知识分类，名称叫做通用，是新知识的默认分类
if __name__ == "__main__":
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if db.scalar(select(Category.cid).limit(1)) is None:
            db.add(Category(name="通用", description="新知识的默认分类"))
            db.commit()
