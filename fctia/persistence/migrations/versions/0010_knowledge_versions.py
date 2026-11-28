"""Preserve previous knowledge; revision approval retires predecessor."""
from alembic import op
revision="0010_knowledge_versions"
down_revision="0009_memory_shares"
branch_labels=None
depends_on=None

def upgrade():
    op.execute("""ALTER TABLE office_runtime.knowledge
        ADD COLUMN supersedes uuid UNIQUE REFERENCES office_runtime.knowledge(id),
        ADD COLUMN retired_at timestamptz,
        ADD COLUMN retired_by text,
        ADD CONSTRAINT retirement_pair CHECK ((retired_at IS NULL)=(retired_by IS NULL)),
        ADD CONSTRAINT revision_not_self CHECK (supersedes IS DISTINCT FROM id)""")
    op.execute("""CREATE FUNCTION office_runtime.guard_knowledge_revision() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
          IF OLD.unit_id IS NOT NULL AND (
              NEW.content IS DISTINCT FROM OLD.content OR
              NEW.scope IS DISTINCT FROM OLD.scope OR
              NEW.source IS DISTINCT FROM OLD.source OR
              NEW.supersedes IS DISTINCT FROM OLD.supersedes OR
              (OLD.retired_at IS NOT NULL AND
                (NEW.retired_at IS DISTINCT FROM OLD.retired_at OR NEW.retired_by IS DISTINCT FROM OLD.retired_by))
          ) THEN RAISE EXCEPTION 'Immutable knowledge version'; END IF;
          RETURN NEW;
        END $$""")
    op.execute("""CREATE TRIGGER guard_knowledge_revision BEFORE UPDATE ON office_runtime.knowledge
        FOR EACH ROW EXECUTE FUNCTION office_runtime.guard_knowledge_revision()""")
    op.execute("""DROP POLICY shared_knowledge_read ON office_runtime.knowledge""")
    op.execute("""CREATE POLICY shared_knowledge_read ON office_runtime.knowledge FOR SELECT USING (
      state='approved' AND retired_at IS NULL AND unit_id IS NOT NULL AND current_setting('fctia.mode',true)='institutional'
      AND EXISTS(SELECT 1 FROM office_runtime.knowledge_shares s JOIN office_runtime.units u ON u.id=s.owner_unit AND u.active
        WHERE s.knowledge_id=knowledge.id AND s.owner_unit=knowledge.unit_id AND s.owner_scope=knowledge.scope
        AND s.target_unit::text=current_setting('fctia.unit',true)
        AND s.target_scope=current_setting('fctia.scope',true) AND s.revoked_at IS NULL))""")
    # Shared vectors must not acquire write privileges from the expanded SELECT policy.
    op.execute("DROP POLICY parent_boundary ON office_runtime.embeddings")
    op.execute("""CREATE POLICY embedding_read ON office_runtime.embeddings FOR SELECT USING
        (EXISTS(SELECT 1 FROM office_runtime.knowledge k WHERE k.id=knowledge_id))""")
    owned="""EXISTS(SELECT 1 FROM office_runtime.knowledge k WHERE k.id=knowledge_id AND
        ((k.unit_id IS NULL AND current_setting('fctia.mode',true)='lab') OR
        (current_setting('fctia.mode',true)='institutional' AND k.unit_id::text=current_setting('fctia.unit',true)
        AND k.scope=current_setting('fctia.scope',true))))"""
    op.execute(f"CREATE POLICY embedding_insert ON office_runtime.embeddings FOR INSERT WITH CHECK ({owned})")
    op.execute(f"CREATE POLICY embedding_update ON office_runtime.embeddings FOR UPDATE USING ({owned}) WITH CHECK ({owned})")
    op.execute(f"CREATE POLICY embedding_delete ON office_runtime.embeddings FOR DELETE USING ({owned})")
def downgrade():
    raise RuntimeError("Restore verified backup instead of destructive downgrade")
