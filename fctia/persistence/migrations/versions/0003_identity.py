"""Institutional directory foundation. No automatic user provisioning."""
from alembic import op
revision="0003_identity"
down_revision="0002_vectors"
branch_labels=None
depends_on=None

def upgrade():
    op.execute("""CREATE TABLE office_runtime.units (
        id uuid PRIMARY KEY,
        code text NOT NULL UNIQUE CHECK(length(trim(code))>0),
        name text NOT NULL CHECK(length(trim(name))>0),
        kind text NOT NULL CHECK(kind IN ('departamento','curso','setor','direcao','orgao_colegiado')),
        active boolean NOT NULL DEFAULT true
    )""")
    op.execute("""CREATE TABLE office_runtime.principals (
        id uuid PRIMARY KEY, issuer text NOT NULL, subject text NOT NULL,
        display_name text NOT NULL, active boolean NOT NULL DEFAULT true,
        UNIQUE(issuer,subject)
    )""")
    op.execute("""CREATE TABLE office_runtime.memberships (
        principal_id uuid NOT NULL REFERENCES office_runtime.principals(id),
        unit_id uuid NOT NULL REFERENCES office_runtime.units(id),
        role text NOT NULL CHECK(role IN ('direcao','secretaria','servicos','auditoria','agente')),
        scope text NOT NULL CHECK(scope IN ('coordenador','executivo','documental','operacional')),
        PRIMARY KEY(principal_id,unit_id,role,scope)
    )""")

def downgrade():
    raise RuntimeError("Restore verified backup instead of destructive downgrade")
