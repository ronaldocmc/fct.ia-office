"""Dedicated indexer membership, provisioned separately from human roles."""
from alembic import op
revision="0012_indexer_role"
down_revision="0011_retrieval_experiments"
branch_labels=None
depends_on=None

def upgrade():
    op.execute("ALTER TABLE office_runtime.memberships DROP CONSTRAINT memberships_role_check")
    op.execute("""ALTER TABLE office_runtime.memberships ADD CONSTRAINT memberships_role_check
      CHECK(role IN ('direcao','secretaria','servicos','auditoria','agente','indexador'))""")

def downgrade():
    raise RuntimeError("Restore verified backup instead of destructive downgrade")
