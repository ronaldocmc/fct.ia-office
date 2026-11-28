"""Explicit administrators and append-only directory audit."""
from alembic import op
revision="0005_admin_audit"
down_revision="0004_unit_ownership"
branch_labels=None
depends_on=None

def upgrade():
    op.execute("""CREATE TABLE office_runtime.directory_admins (
        principal_id uuid PRIMARY KEY REFERENCES office_runtime.principals(id)
    )""")
    op.execute("""CREATE TABLE office_runtime.directory_audit (
        seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        actor uuid NOT NULL REFERENCES office_runtime.principals(id),
        action text NOT NULL, object_id uuid,
        details jsonb NOT NULL, occurred_at timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("""CREATE FUNCTION office_runtime.reject_audit_change() RETURNS trigger
        LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'audit is append only'; END; $$""")
    op.execute("""CREATE TRIGGER directory_audit_immutable BEFORE UPDATE OR DELETE ON office_runtime.directory_audit
        FOR EACH ROW EXECUTE FUNCTION office_runtime.reject_audit_change()""")
    op.execute("ALTER TABLE office_runtime.units DROP CONSTRAINT units_kind_check")
    op.execute("""ALTER TABLE office_runtime.units ADD CHECK(kind IN
        ('departamento','curso','setor','direcao','orgao_colegiado','comissao','equipe'))""")
def downgrade():
    raise RuntimeError("Restore verified backup instead of destructive downgrade")
