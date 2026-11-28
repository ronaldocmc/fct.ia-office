"""Immutable provenance for curated learning from approved tasks."""
from alembic import op
revision="0008_learning"
down_revision="0007_paperclip_links"
branch_labels=None
depends_on=None

def upgrade():
    op.execute("""CREATE TABLE office_runtime.knowledge_origins (
        knowledge_id uuid PRIMARY KEY REFERENCES office_runtime.knowledge(id),
        task_id uuid NOT NULL UNIQUE REFERENCES office_runtime.tasks(id),
        author text NOT NULL,
        content_sha256 text NOT NULL CHECK(length(content_sha256)=64),
        created_at timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("ALTER TABLE office_runtime.knowledge_origins ENABLE ROW LEVEL SECURITY")
    op.execute("""CREATE POLICY origin_boundary ON office_runtime.knowledge_origins
        USING (EXISTS(SELECT 1 FROM office_runtime.knowledge k WHERE k.id=knowledge_id)
        AND EXISTS(SELECT 1 FROM office_runtime.tasks t WHERE t.id=task_id))
        WITH CHECK (EXISTS(SELECT 1 FROM office_runtime.knowledge k WHERE k.id=knowledge_id)
        AND EXISTS(SELECT 1 FROM office_runtime.tasks t WHERE t.id=task_id))""")
    op.execute("""CREATE TRIGGER origin_immutable BEFORE UPDATE OR DELETE ON office_runtime.knowledge_origins
        FOR EACH ROW EXECUTE FUNCTION office_runtime.reject_audit_change()""")
def downgrade():
    raise RuntimeError("Restore verified backup instead of destructive downgrade")
