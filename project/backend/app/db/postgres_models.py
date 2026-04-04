from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.sql import func

Base = declarative_base()

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    full_name = Column(String)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class UserProgress(Base):
    __tablename__ = "user_progress"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    concept_id = Column(String, index=True)   # id узла из Neo4j (например, "Python")
    status = Column(String)  # "not_started", "in_progress", "completed"
    score = Column(Float, default=0.0)
    last_accessed = Column(DateTime(timezone=True), onupdate=func.now())
    interactions = Column(JSON, default=list)  # список действий: просмотр, лайк, время

class UserInteraction(Base):
    __tablename__ = "user_interactions"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    concept_id = Column(String)
    action = Column(String)   # "view", "like", "time_spent"
    value = Column(Float)     # для time_spent - секунды, для like - 1/0
    created_at = Column(DateTime(timezone=True), server_default=func.now())