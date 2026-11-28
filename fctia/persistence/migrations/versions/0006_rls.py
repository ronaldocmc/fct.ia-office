"""RLS defense in depth for non-owner service roles.
Trusted server sets transaction-local context after membership validation.
Not protection against a compromised service credential able to set arbitrary context.
"""
from alembic import op
revision="0006_rls"
down_revision="0005_admin_audit"
branch_labels=None
depends_on=None

def upgrade():
    # No role creation or grants: administrator provisions dedicated non-owner roles.
    unit="unit_id::text = nullif(current_setting('fctia.unit',true),'')"
    scope="nullif(current_setting('fctia.scope',true),'')"
    lab="unit_id IS NULL AND current_setting('fctia.mode',true) = 'lab'"
    institutional="current_setting('fctia.mode',true) = 'institutional'"
    for table,column in (("tasks","agent"),("knowledge","scope")):
        expr=f"(({lab}) OR ({institutional} AND {unit} AND {column} = {scope}))"
        op.execute(f"ALTER TABLE office_runtime.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY runtime_boundary ON office_runtime.{table} USING ({expr}) WITH CHECK ({expr})")
    for table,parent,key in (("events","tasks","task_id"),("embeddings","knowledge","knowledge_id")):
        expr=f"EXISTS (SELECT 1 FROM office_runtime.{parent} p WHERE p.id={table}.{key})"
        op.execute(f"ALTER TABLE office_runtime.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY parent_boundary ON office_runtime.{table} USING ({expr}) WITH CHECK ({expr})")
def downgrade():
    raise RuntimeError("Restore verified backup instead of destructive downgrade")
