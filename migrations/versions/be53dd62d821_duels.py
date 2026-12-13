"""Add live duels without modifying earlier battles or teams."""
from alembic import op
import sqlalchemy as sa

revision = "be53dd62d821"
down_revision = "cac825581e64"
branch_labels = depends_on = None


def upgrade():
    op.create_table('duel',
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('challenger', sa.Integer, sa.ForeignKey('user.id'), nullable=False),
        sa.Column('recipient', sa.Integer, sa.ForeignKey('user.id'), nullable=False),
        sa.Column('status', sa.String(16), nullable=False),
        sa.Column('state', sa.JSON, nullable=False),
        sa.Column('version', sa.Integer, nullable=False),
        sa.Column('updated', sa.Integer, nullable=False),
        sa.Column('result_id', sa.Integer, sa.ForeignKey('battle.id'), unique=True))
    op.create_table('seat',
        sa.Column('trainer_id', sa.Integer, sa.ForeignKey('user.id'), primary_key=True),
        sa.Column('duel_id', sa.Integer, sa.ForeignKey('duel.id'), nullable=False))


def downgrade():
    op.drop_table('seat')
    op.drop_table('duel')
