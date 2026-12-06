"""Single application model: drop unused loan/EMI and confidence columns, make sensitive fields optional

Revision ID: c4a1f0d2e7b3
Revises: 76bb11dbd835
Create Date: 2026-12-06 14:10:00

loan_amount, emi and interest_rate were never populated with real values (the
form always sent 0) and lr_confidence / rf_confidence are replaced by the
default probability plus the policy threshold. age, personal_status and
foreign_worker are no longer model inputs, so they become optional.
"""
from alembic import op
import sqlalchemy as sa


revision = "c4a1f0d2e7b3"
down_revision = "76bb11dbd835"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("credit_applications", schema=None) as batch_op:
        batch_op.drop_column("loan_amount")
        batch_op.drop_column("emi")
        batch_op.drop_column("interest_rate")
        batch_op.drop_column("lr_confidence")
        batch_op.drop_column("rf_confidence")
        batch_op.alter_column("age", existing_type=sa.Integer(), nullable=True)
        batch_op.alter_column("personal_status", existing_type=sa.String(length=80), nullable=True)
        batch_op.alter_column("foreign_worker", existing_type=sa.String(length=40), nullable=True)


def downgrade():
    with op.batch_alter_table("credit_applications", schema=None) as batch_op:
        batch_op.alter_column("foreign_worker", existing_type=sa.String(length=40), nullable=False)
        batch_op.alter_column("personal_status", existing_type=sa.String(length=80), nullable=False)
        batch_op.alter_column("age", existing_type=sa.Integer(), nullable=False)
        batch_op.add_column(sa.Column("rf_confidence", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("lr_confidence", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("interest_rate", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("emi", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("loan_amount", sa.Float(), nullable=True))
