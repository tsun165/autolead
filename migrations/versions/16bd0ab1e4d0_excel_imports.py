"""excel imports (ADR-045)

Revision ID: 16bd0ab1e4d0
Revises: 9f450f2441b7
Create Date: 2026-10-09 16:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '16bd0ab1e4d0'
down_revision: Union[str, Sequence[str], None] = '9f450f2441b7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'imports',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('filename', sa.Text(), nullable=False),
        sa.Column('file_sha256', sa.Text(), nullable=False),
        sa.Column('status', sa.Text(), nullable=False),
        sa.Column('header_row', sa.Integer(), nullable=False),
        sa.Column('columns', sa.JSON(), nullable=False),
        sa.Column('questions', sa.JSON(), nullable=False),
        sa.Column('error', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('undone_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_imports_file_sha256'), 'imports', ['file_sha256'], unique=False)
    op.create_table(
        'import_rows',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('import_id', sa.Integer(), nullable=False),
        sa.Column('row_no', sa.Integer(), nullable=False),
        sa.Column('cells', sa.JSON(), nullable=True),
        sa.Column('state', sa.Text(), nullable=False),
        sa.Column('lead_id', sa.Integer(), nullable=True),
        sa.Column('raw_entry_id', sa.Integer(), nullable=True),
        sa.Column('error', sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(['import_id'], ['imports.id']),
        sa.ForeignKeyConstraint(['lead_id'], ['leads.id']),
        sa.ForeignKeyConstraint(['raw_entry_id'], ['raw_entries.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('import_id', 'row_no'),
    )
    op.add_column('raw_entries', sa.Column('import_id', sa.Integer(), nullable=True))
    op.create_foreign_key('raw_entries_import_id_fkey', 'raw_entries', 'imports', ['import_id'], ['id'])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint('raw_entries_import_id_fkey', 'raw_entries', type_='foreignkey')
    op.drop_column('raw_entries', 'import_id')
    op.drop_table('import_rows')
    op.drop_index(op.f('ix_imports_file_sha256'), table_name='imports')
    op.drop_table('imports')
