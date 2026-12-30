"""Add credit reports"""
import sqlalchemy as sa
from alembic import op

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'report_loans',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('document_id', sa.Integer(), nullable=False),
        sa.Column('lender', sa.Text(), nullable=False),
        sa.Column('kind', sa.Text(), nullable=False),
        sa.Column('active', sa.Boolean(), nullable=False),
        sa.Column('emi_paise', sa.BigInteger(), nullable=False),
        sa.Column('overdue_paise', sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(['document_id'], ['documents.id'],
                                name=op.f('fk_report_loans_document_id')),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_report_loans')),
    )
    op.create_index(op.f('ix_report_loans_document_id'), 'report_loans', ['document_id'])
    with op.batch_alter_table('rule_results') as batch_op:
        batch_op.alter_column('passed', existing_type=sa.Boolean(), nullable=True)
    # Undecided applications now need a credit report, so they must be reviewed again.
    op.execute("UPDATE applications SET status = 'new' WHERE status IN ('extracted', 'reviewed')")


def downgrade() -> None:
    op.execute("DELETE FROM rule_results WHERE passed IS NULL")
    with op.batch_alter_table('rule_results') as batch_op:
        batch_op.alter_column('passed', existing_type=sa.Boolean(), nullable=False)
    op.drop_table('report_loans')
