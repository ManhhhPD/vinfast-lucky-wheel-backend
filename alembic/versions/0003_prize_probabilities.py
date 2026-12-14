"""Update prize probabilities and display order for the campaign."""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

prizes = sa.table(
    "prizes",
    sa.column("code", sa.String),
    sa.column("probability_bp", sa.Integer),
    sa.column("sort_order", sa.Integer),
)


def update_prizes(weights):
    for sort_order, (code, weight) in enumerate(weights):
        op.execute(
            prizes.update()
            .where(prizes.c.code == op.inline_literal(code))
            .values(
                probability_bp=op.inline_literal(weight),
                sort_order=op.inline_literal(sort_order),
            )
        )


def upgrade():
    update_prizes([
        ("cash_100k", 3000),
        # Revision 0002 renamed this prize to Tiền mặt 200.000đ.
        ("combo", 3000),
        ("cash_300k", 3000),
        ("cash_500k", 500),
        ("voucher_1m", 500),
        ("feliz_2027", 0),
    ])


def downgrade():
    update_prizes([
        ("cash_100k", 2500),
        ("cash_300k", 2000),
        ("cash_500k", 1500),
        ("voucher_1m", 1500),
        ("combo", 2500),
        ("feliz_2027", 0),
    ])
