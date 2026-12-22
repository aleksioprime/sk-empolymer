"""One-way broker enrollment queue. No station passwords."""
from alembic import op

revision = "f30a01dcaf40"
down_revision = "a6c42b119ed4"
branch_labels = depends_on = None


def upgrade() -> None:
    op.execute("""CREATE TABLE mqtt_registrar (
        id int PRIMARY KEY CHECK (id = 1), digest varchar(64) NOT NULL
    )""")
    op.execute("""CREATE TABLE mqtt_enrollments (
        name varchar(32) PRIMARY KEY, digest varchar(64) NOT NULL,
        owner_id uuid NOT NULL, verifier varchar(220), state varchar(12) NOT NULL,
        created timestamptz NOT NULL DEFAULT now()
    )""")


def downgrade() -> None:
    op.drop_table("mqtt_enrollments")
    op.drop_table("mqtt_registrar")
