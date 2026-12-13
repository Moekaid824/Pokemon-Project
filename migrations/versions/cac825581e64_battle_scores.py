"""Preserve battle scores. Legacy matches have unknown results."""
from alembic import op
import sqlalchemy as sa

revision = "cac825581e64"
down_revision = "72a25b39695b"
branch_labels = depends_on = None


def upgrade():
    for name in ("attacker_score", "defender_score"):
        op.add_column("battle", sa.Column(name, sa.Integer(), nullable=True))


def downgrade():
    with op.batch_alter_table("battle") as batch:
        batch.drop_column("defender_score")
        batch.drop_column("attacker_score")
