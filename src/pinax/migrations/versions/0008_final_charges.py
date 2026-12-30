# SPDX-License-Identifier: Apache-2.0
"""Charges that can be relied on: months closed with their charges kept, and what is known of the folders a scan could
not read, which are not empty (unread.py).

Revision ID: 0008
Revises: 0007
Created: 2026-12-29 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0008'
down_revision: str | None = '0007'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('closed_month',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('month', sa.String(length=7), nullable=False),
    sa.Column('closed_at', sa.DateTime(), nullable=False),
    sa.Column('closed_by_id', sa.Integer(), nullable=True),
    sa.Column('charges', sa.JSON(), nullable=False),
    sa.ForeignKeyConstraint(['closed_by_id'], ['user.id'], name=op.f('fk_closed_month_closed_by_id_user'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_closed_month')),
    sa.UniqueConstraint('month', name=op.f('uq_closed_month_month'))
    )
    op.create_table('unread_folder',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('snapshot_id', sa.Integer(), nullable=False),
    sa.Column('path', sa.String(length=4096), nullable=False),
    sa.Column('bytes', sa.BigInteger(), nullable=False),
    sa.Column('seen_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['snapshot_id'], ['snapshot.id'], name=op.f('fk_unread_folder_snapshot_id_snapshot'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_unread_folder'))
    )
    with op.batch_alter_table('unread_folder') as batch_op:
        batch_op.create_index(batch_op.f('ix_unread_folder_snapshot_id'), ['snapshot_id'], unique=False)
    op.add_column('folder_stat', sa.Column('unread_bytes', sa.BigInteger(), server_default='0', nullable=False))
    op.add_column('marked_folder_stat', sa.Column('unread_bytes', sa.BigInteger(), server_default='0', nullable=False))


def downgrade() -> None:
    for table in ('marked_folder_stat', 'folder_stat'):
        with op.batch_alter_table(table) as batch_op:
            batch_op.drop_column('unread_bytes')
    op.drop_table('unread_folder')
    op.drop_table('closed_month')
