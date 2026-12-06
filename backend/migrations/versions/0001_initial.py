"""Initial immutable ledger, singleton shared budget, usage and worker lease."""
from alembic import op
import sqlalchemy as sa

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('records', sa.Column('id', sa.String(36), primary_key=True), sa.Column('workspace', sa.String(12), nullable=False), sa.Column('kind', sa.String(40), nullable=False), sa.Column('key', sa.String(180), nullable=False), sa.Column('payload', sa.JSON(), nullable=False), sa.Column('created_at', sa.String(40), nullable=False), sa.UniqueConstraint('workspace', 'kind', 'key'))
    op.create_index('ix_records_workspace', 'records', ['workspace'])
    op.create_index('ix_records_kind', 'records', ['kind'])
    op.create_table('budget', sa.Column('id', sa.Integer(), primary_key=True), sa.Column('spent', sa.BigInteger(), nullable=False), sa.Column('reserved', sa.BigInteger(), nullable=False), sa.Column('blocked', sa.Integer(), nullable=False), sa.Column('version', sa.Integer(), nullable=False))
    op.create_table('usage', sa.Column('id', sa.String(64), primary_key=True), sa.Column('module', sa.String(20), nullable=False), sa.Column('status', sa.String(20), nullable=False), sa.Column('reserved', sa.BigInteger(), nullable=False), sa.Column('cost', sa.BigInteger(), nullable=False), sa.Column('detail', sa.JSON(), nullable=False), sa.Column('created_at', sa.String(40), nullable=False))
    op.create_table('leases', sa.Column('id', sa.String(64), primary_key=True), sa.Column('expires', sa.BigInteger(), nullable=False))
    op.execute(sa.text('INSERT INTO budget (id, spent, reserved, blocked, version) VALUES (1,0,0,0,0)'))
    op.execute(sa.text("INSERT INTO leases (id, expires) VALUES ('worker',0)"))


def downgrade():
    raise RuntimeError('Downgrade destructivo deshabilitado; restaurar backup explícitamente.')
