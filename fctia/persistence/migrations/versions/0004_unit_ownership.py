"""Unit ownership. Existing laboratory rows remain unowned and inaccessible to institutional queries."""
from alembic import op
revision="0004_unit_ownership"
down_revision="0003_identity"
branch_labels=None
depends_on=None

def upgrade():
    op.execute("ALTER TABLE office_runtime.tasks ADD COLUMN unit_id uuid REFERENCES office_runtime.units(id)")
    op.execute("ALTER TABLE office_runtime.knowledge ADD COLUMN unit_id uuid REFERENCES office_runtime.units(id)")
    op.execute("CREATE INDEX tasks_unit_agent ON office_runtime.tasks(unit_id,agent)")
    op.execute("CREATE INDEX knowledge_unit_scope ON office_runtime.knowledge(unit_id,scope,state)")
    op.execute("""CREATE FUNCTION office_runtime.prevent_unit_change() RETURNS trigger
    LANGUAGE plpgsql AS $$
    BEGIN
      IF OLD.unit_id IS DISTINCT FROM NEW.unit_id THEN
        RAISE EXCEPTION 'unit ownership is immutable';
      END IF;
      RETURN NEW;
    END;
    $$""")
    for table in ("tasks","knowledge"):
        op.execute("CREATE TRIGGER immutable_unit BEFORE UPDATE OF unit_id ON office_runtime."+table+
                   " FOR EACH ROW EXECUTE FUNCTION office_runtime.prevent_unit_change()")
def downgrade():
    raise RuntimeError("Restore verified backup instead of destructive downgrade")
