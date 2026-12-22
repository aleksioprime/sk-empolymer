"""Station measurements alongside unchanged ESP readings."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "a6c42b119ed4"
down_revision = "7b2e91c4d5a0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("device_data", sa.Column("metrics", JSONB(), nullable=True))
    op.add_column("device_data", sa.Column("message_id", sa.String(32), nullable=True))
    op.create_index("ix_station_message", "device_data", ["device_id", "message_id"],
                    unique=True, postgresql_where=sa.text("message_id IS NOT NULL"))


def downgrade() -> None:
    op.drop_index("ix_station_message", table_name="device_data")
    op.drop_column("device_data", "message_id")
    op.drop_column("device_data", "metrics")
