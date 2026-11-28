"""Explicit read-only grants; default remains private to unit/profile."""
from alembic import op
revision="0009_memory_shares"
down_revision="0008_learning"
branch_labels=None
depends_on=None

def upgrade():
    op.execute("""CREATE TABLE office_runtime.knowledge_shares (
        knowledge_id uuid NOT NULL REFERENCES office_runtime.knowledge(id),
        owner_unit uuid NOT NULL REFERENCES office_runtime.units(id),
        owner_scope text NOT NULL,
        target_unit uuid NOT NULL REFERENCES office_runtime.units(id),
        target_scope text NOT NULL CHECK(target_scope IN ('coordenador','executivo','documental','operacional')),
        granted_by text NOT NULL, granted_at timestamptz NOT NULL DEFAULT now(),
        revoked_by text, revoked_at timestamptz,
        PRIMARY KEY(knowledge_id,target_unit,target_scope),
        CHECK((revoked_by IS NULL)=(revoked_at IS NULL))
    )""")
    op.execute("""CREATE TABLE office_runtime.knowledge_share_events (
        seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        knowledge_id uuid NOT NULL, target_unit uuid NOT NULL, target_scope text NOT NULL,
        actor text NOT NULL, action text NOT NULL CHECK(action IN ('grant','revoke')),
        occurred_at timestamptz NOT NULL DEFAULT now(),
        FOREIGN KEY(knowledge_id,target_unit,target_scope)
          REFERENCES office_runtime.knowledge_shares(knowledge_id,target_unit,target_scope)
    )""")
    op.execute("ALTER TABLE office_runtime.knowledge_shares ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE office_runtime.knowledge_share_events ENABLE ROW LEVEL SECURITY")
    owner="owner_unit::text=current_setting('fctia.unit',true) AND owner_scope=current_setting('fctia.scope',true)"
    target="target_unit::text=current_setting('fctia.unit',true) AND target_scope=current_setting('fctia.scope',true)"
    mode="current_setting('fctia.mode',true)='institutional'"
    op.execute(f"CREATE POLICY share_read ON office_runtime.knowledge_shares FOR SELECT USING ({mode} AND (({owner}) OR ({target} AND revoked_at IS NULL)))")
    op.execute(f"CREATE POLICY share_insert ON office_runtime.knowledge_shares FOR INSERT WITH CHECK ({mode} AND {owner})")
    op.execute(f"CREATE POLICY share_update ON office_runtime.knowledge_shares FOR UPDATE USING ({mode} AND {owner}) WITH CHECK ({mode} AND {owner})")
    op.execute("""CREATE POLICY share_event_boundary ON office_runtime.knowledge_share_events
      USING (EXISTS (SELECT 1 FROM office_runtime.knowledge_shares s WHERE
        s.knowledge_id=knowledge_share_events.knowledge_id AND s.target_unit=knowledge_share_events.target_unit
        AND s.target_scope=knowledge_share_events.target_scope
        AND s.owner_unit::text=current_setting('fctia.unit',true)
        AND s.owner_scope=current_setting('fctia.scope',true)
        AND current_setting('fctia.mode',true)='institutional'))""")
    op.execute("""CREATE TRIGGER immutable_share_events BEFORE UPDATE OR DELETE ON office_runtime.knowledge_share_events
      FOR EACH ROW EXECUTE FUNCTION office_runtime.reject_audit_change()""")
    op.execute("""CREATE POLICY shared_knowledge_read ON office_runtime.knowledge FOR SELECT USING (
      state='approved' AND unit_id IS NOT NULL AND current_setting('fctia.mode',true)='institutional'
      AND EXISTS(SELECT 1 FROM office_runtime.knowledge_shares s WHERE s.knowledge_id=knowledge.id
        AND s.owner_unit=knowledge.unit_id AND s.owner_scope=knowledge.scope
        AND s.target_unit::text=current_setting('fctia.unit',true)
        AND s.target_scope=current_setting('fctia.scope',true) AND s.revoked_at IS NULL))""")
def downgrade():
    raise RuntimeError("Restore verified backup instead of destructive downgrade")
