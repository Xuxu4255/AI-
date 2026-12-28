import uuid

from sqlalchemy import JSON, Column, ForeignKey, Integer, String

from app.database import Base


def new_id() -> str:
    return uuid.uuid4().hex


class Conversation(Base):
    __tablename__ = "assistant_conversations"

    id = Column(String(32), primary_key=True, default=new_id)
    owner_id = Column(Integer, ForeignKey("users.uid"), nullable=False, index=True)
    title = Column(String(80), nullable=False)
    turns = Column(Integer, nullable=False, default=0)
    messages = Column(JSON, nullable=False, default=list)


class Quiz(Base):
    __tablename__ = "assistant_quizzes"

    id = Column(String(32), primary_key=True, default=new_id)
    owner_id = Column(Integer, ForeignKey("users.uid"), nullable=False, index=True)
    title = Column(String(100), nullable=False)
    scope = Column(JSON, nullable=False)
    sources = Column(JSON, nullable=False)
    questions = Column(JSON, nullable=False)
