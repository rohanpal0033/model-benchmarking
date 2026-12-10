from datetime import datetime, timezone
from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    pipeline_type: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(40), default="active")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    owner = relationship("User", back_populates="projects")
    datasets = relationship("Dataset", back_populates="project", cascade="all, delete-orphan", passive_deletes=True)
    annotators = relationship("Annotator", back_populates="project", cascade="all, delete-orphan", passive_deletes=True)
    models = relationship("ModelRegistry", back_populates="project", cascade="all, delete-orphan", passive_deletes=True)
    annotation_files = relationship("AnnotationFile", back_populates="project", cascade="all, delete-orphan", passive_deletes=True)
    comparisons = relationship("Comparison", back_populates="project", cascade="all, delete-orphan", passive_deletes=True)
    tasks = relationship("BenchmarkTask", back_populates="project", cascade="all, delete-orphan", passive_deletes=True)
    checkpoints = relationship("ModelCheckpoint", back_populates="project", cascade="all, delete-orphan", passive_deletes=True)
