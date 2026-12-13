"""Keep progression separate for trainers sharing the same catch."""
from alembic import op
import sqlalchemy as sa

revision = 'aa2df833bb11'
down_revision = 'fba63c8d3201'
branch_labels = depends_on = None


def upgrade():
    op.add_column('user', sa.Column('progress', sa.JSON()))
    op.add_column('user', sa.Column('revision', sa.Integer(), nullable=False, server_default='1'))


def downgrade():
    with op.batch_alter_table('user') as batch:
        batch.drop_column('progress')
        batch.drop_column('revision')
