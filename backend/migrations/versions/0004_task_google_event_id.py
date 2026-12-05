"""Remember each task's Google Calendar event id so deleting the task can delete the event."""
from alembic import op
import sqlalchemy as sa

revision = "0004_task_google_event_id"
down_revision = "0003_google_tokens"
branch_labels = None
depends_on = None


def upgrade():
    """Add the nullable google_event_id column to tasks."""
    op.add_column("tasks", sa.Column("google_event_id", sa.String(1024), nullable=True))


def downgrade():
    """Remove the column (existing events just won't be auto-deleted anymore)."""
    op.drop_column("tasks", "google_event_id")
