"""Private storage trade offers."""
from alembic import op
import sqlalchemy as sa

revision = 'ca2026ab1001'
down_revision = 'aa2df833bb11'
branch_labels = depends_on = None


def upgrade():
    op.create_table('trade',
        sa.Column('id',sa.Integer,primary_key=True),
        sa.Column('sender',sa.Integer,sa.ForeignKey('user.id'),nullable=False),
        sa.Column('receiver',sa.Integer,sa.ForeignKey('user.id'),nullable=False),
        sa.Column('offered',sa.String,nullable=False),
        sa.Column('wanted',sa.String,nullable=False),
        sa.Column('status',sa.String,nullable=False),
        sa.Column('version',sa.Integer,nullable=False))


def downgrade():
    op.drop_table('trade')
