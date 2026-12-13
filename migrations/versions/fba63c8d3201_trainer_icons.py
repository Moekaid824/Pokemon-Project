"""Optional trainer icon for existing and new accounts."""
from alembic import op
import sqlalchemy as sa

revision = 'fba63c8d3201'
down_revision = 'be53dd62d821'
branch_labels = depends_on = None


def upgrade():
    op.add_column('user', sa.Column('avatar', sa.String(12), nullable=True))


def downgrade():
    with op.batch_alter_table('user') as batch:
        batch.drop_column('avatar')
