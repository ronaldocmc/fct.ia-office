import os
import unittest
from uuid import uuid4

@unittest.skipUnless(os.getenv("FCTIA_TEST_DSN"),"Disposable PostgreSQL required")
class RLSBoundary(unittest.TestCase):
    def test_non_owner_role(self):
        import psycopg
        from psycopg import sql
        from psycopg.types.json import Jsonb
        role="office_test_"+uuid4().hex
        a,b,t1,t2,lab=[str(uuid4()) for _ in range(5)]
        with psycopg.connect(os.environ["FCTIA_TEST_DSN"]) as db:
            # Roll back all fixtures and role grants, even on success.
            try:
                db.execute(sql.SQL("CREATE ROLE {} NOLOGIN NOSUPERUSER NOBYPASSRLS").format(sql.Identifier(role)))
                db.execute(sql.SQL("GRANT USAGE ON SCHEMA office_runtime TO {}").format(sql.Identifier(role)))
                db.execute(sql.SQL("GRANT SELECT,INSERT,UPDATE ON office_runtime.tasks TO {}").format(sql.Identifier(role)))
                for ident in (a,b):
                    db.execute("INSERT INTO office_runtime.units(id,code,name,kind) VALUES (%s,%s,'Fixture','setor')",(ident,ident))
                for ident,unit in ((t1,a),(t2,b),(lab,None)):
                    db.execute("INSERT INTO office_runtime.tasks(id,unit_id,title,skill,payload,state,agent) VALUES (%s,%s,'Fixture','briefing',%s,'created','executivo')",(ident,unit,Jsonb({"synthetic":True})))
                db.execute(sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier(role)))
                def visible():
                    return {str(r[0]) for r in db.execute("SELECT id FROM office_runtime.tasks WHERE id IN (%s,%s,%s)",(t1,t2,lab))}
                self.assertEqual(visible(),set())
                db.execute("SELECT set_config('fctia.mode','institutional',true),set_config('fctia.unit',%s,true),set_config('fctia.scope','executivo',true)",(a,))
                self.assertEqual(visible(),{t1})
                self.assertEqual(db.execute("UPDATE office_runtime.tasks SET title='Denied' WHERE id=%s",(t2,)).rowcount,0)
                db.execute("SELECT set_config('fctia.scope','documental',true)")
                self.assertEqual(visible(),set())
                db.execute("SELECT set_config('fctia.mode','lab',true)")
                self.assertEqual(visible(),{lab})
            finally:
                db.rollback()
