# SPDX-License-Identifier: Apache-2.0
"""When a filesystem was out of use: labs are not charged for it then (filesystems.py).

Revision ID: 0009
Revises: 0008
Created: 2026-12-29 18:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0009'
down_revision: str | None = '0008'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('retirement',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('filesystem_id', sa.Integer(), nullable=False),
    sa.Column('starts', sa.Date(), nullable=False),
    sa.Column('ends', sa.Date(), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['filesystem_id'], ['filesystem.id'], name=op.f('fk_retirement_filesystem_id_filesystem'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_retirement')),
    sa.UniqueConstraint('filesystem_id', 'starts', name=op.f('uq_retirement_filesystem_id_starts'))
    )
    with op.batch_alter_table('retirement') as batch_op:
        batch_op.create_index(batch_op.f('ix_retirement_filesystem_id'), ['filesystem_id'], unique=False)


def downgrade() -> None:
    op.drop_table('retirement')
