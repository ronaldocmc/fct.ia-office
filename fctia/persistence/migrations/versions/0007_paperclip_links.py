"""Persistent one-to-one issue mapping; Office remains authoritative."""
from alembic import op
revision="0007_paperclip_links"
down_revision="0006_rls"
branch_labels=None
depends_on=None

def upgrade():
    op.execute("""CREATE TABLE office_runtime.paperclip_links (
      task_id uuid PRIMARY KEY REFERENCES office_runtime.tasks(id),
      company_id uuid NOT NULL,
      issue_id uuid NOT NULL,
      agent_id uuid NOT NULL,
      created_at timestamptz NOT NULL DEFAULT now(),
      UNIQUE(company_id,issue_id)
    )""")
    op.execute("""CREATE TABLE office_runtime.paperclip_sync (
      seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
      task_id uuid NOT NULL REFERENCES office_runtime.paperclip_links(task_id),
      actor text NOT NULL, office_state text NOT NULL,
      observed_at timestamptz NOT NULL DEFAULT now()
    )""")
    for table in ("paperclip_links","paperclip_sync"):
        op.execute(f"ALTER TABLE office_runtime.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""CREATE POLICY task_boundary ON office_runtime.{table}
          USING (EXISTS (SELECT 1 FROM office_runtime.tasks t WHERE t.id={table}.task_id))
          WITH CHECK (EXISTS (SELECT 1 FROM office_runtime.tasks t WHERE t.id={table}.task_id))""")
        op.execute(f"""CREATE TRIGGER immutable_record BEFORE UPDATE OR DELETE ON office_runtime.{table}
          FOR EACH ROW EXECUTE FUNCTION office_runtime.reject_audit_change()""")
def downgrade():
    raise RuntimeError("Restore verified backup instead of destructive downgrade")
