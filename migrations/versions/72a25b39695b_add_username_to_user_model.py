"""Add username to User model

Revision ID: 72a25b39695b
Revises: 1f1f1cbd01a2
Create Date: 2023-04-08 21:22:11.832837

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '72a25b39695b'
down_revision = '1f1f1cbd01a2'
branch_labels = None
depends_on = None


def upgrade():
    # Earlier SQLite installs may have reached the battle revision without users.
    if not sa.inspect(op.get_bind()).has_table("user"):
        op.create_table("user",
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("first_name", sa.String, nullable=False),
            sa.Column("last_name", sa.String, nullable=False),
            sa.Column("email", sa.String, nullable=False, unique=True),
            sa.Column("password", sa.String),
            sa.Column("created_on", sa.DateTime),
        )
    op.add_column("user", sa.Column("username", sa.String()))
    users = sa.table("user", sa.column("username"), sa.column("email"))
    op.execute(users.update().values(username=users.c.email))
    with op.batch_alter_table("user") as batch:
        batch.alter_column("username", existing_type=sa.String(), nullable=False)
        batch.create_unique_constraint("uq_user_username", ["username"])


def downgrade():
    with op.batch_alter_table("user") as batch:
        batch.drop_column("username")
