from datetime import datetime, timezone
from sqlalchemy import DateTime, ForeignKey, String, Text, Integer, Float
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class ModelRegistry(Base):
    __tablename__ = "model_registry"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(150))
    version: Mapped[str | None] = mapped_column(String(100), nullable=True)
    framework: Mapped[str | None] = mapped_column(String(100), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    
    # New columns for benchmark tracking
    latest_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latest_inference_time: Mapped[float | None] = mapped_column(Float, nullable=True)
    latest_benchmark_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    checkpoint_size_mb: Mapped[float | None] = mapped_column(Float, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    project = relationship("Project", back_populates="models")
    checkpoints = relationship("ModelCheckpoint", back_populates="model", cascade="all, delete-orphan", passive_deletes=True)

    @property
    def has_checkpoint(self) -> bool:
        return len(self.checkpoints) > 0
