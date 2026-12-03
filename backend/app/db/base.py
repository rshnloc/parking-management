"""SQLAlchemy declarative base and database initialization helpers."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class for all StrataPark ORM models."""
