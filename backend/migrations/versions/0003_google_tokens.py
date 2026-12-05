"""Add the google_tokens table for the Google Calendar integration."""
from alembic import op
import sqlalchemy as sa

revision = "0003_google_tokens"
down_revision = "0002_users_and_task_details"
branch_labels = None
depends_on = None


def upgrade():
    """Create one row per user who connected Google Calendar."""
    op.create_table(
        "google_tokens",
        sa.Column("user_id", sa.Integer(), primary_key=True),
        sa.Column("access_token", sa.Text(), nullable=False),
        sa.Column("refresh_token", sa.Text(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_google_tokens_user_id_users", ondelete="CASCADE"),
    )


def downgrade():
    """Remove the table (users just have to reconnect Google afterwards)."""
    op.drop_table("google_tokens")
