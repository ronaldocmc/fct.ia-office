"""Audit records for experimental retrieval; no copied document contents."""
from alembic import op
revision="0011_retrieval_experiments"
down_revision="0010_knowledge_versions"
branch_labels=None
depends_on=None

def upgrade():
    op.execute("""CREATE TABLE office_runtime.retrieval_experiments (
        id uuid PRIMARY KEY,
        unit_id uuid NOT NULL REFERENCES office_runtime.units(id),
        scope text NOT NULL,
        actor text NOT NULL,
        model text NOT NULL,
        query_sha256 text NOT NULL CHECK(length(query_sha256)=64),
        evidence jsonb NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("ALTER TABLE office_runtime.retrieval_experiments ENABLE ROW LEVEL SECURITY")
    op.execute("""CREATE POLICY experiment_boundary ON office_runtime.retrieval_experiments
      USING (current_setting('fctia.mode',true)='institutional'
        AND unit_id::text=current_setting('fctia.unit',true)
        AND scope=current_setting('fctia.scope',true))
      WITH CHECK (current_setting('fctia.mode',true)='institutional'
        AND unit_id::text=current_setting('fctia.unit',true)
        AND scope=current_setting('fctia.scope',true))""")
    op.execute("""CREATE TRIGGER immutable_experiments BEFORE UPDATE OR DELETE ON office_runtime.retrieval_experiments
      FOR EACH ROW EXECUTE FUNCTION office_runtime.reject_audit_change()""")
    op.execute("CREATE INDEX experiments_context ON office_runtime.retrieval_experiments(unit_id,scope,created_at DESC)")
def downgrade():
    raise RuntimeError("Restore verified backup instead of destructive downgrade")
