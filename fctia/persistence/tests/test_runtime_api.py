import os
import unittest
from uuid import uuid4
from fctia.local_api import Office

@unittest.skipUnless(os.getenv("FCTIA_TEST_DSN"),"PostgreSQL disposable required")
class RuntimeAPI(unittest.TestCase):
    def test_lifecycle(self):
        dsn=os.environ["FCTIA_TEST_DSN"]
        office=Office(postgres_dsn=dsn)
        title="Procedimento "+str(uuid4())
        try:
            k=office.brain.propose("documental",title+" referência","fixture")
            office.brain.approve("documental",k,"test")
            task=office.dispatch("POST","/api/tasks",{"title":title,"skill":"minuta_oficio","payload":{"synthetic":True,"destinatario":"Teste","assunto":"Teste","texto":"Teste"}})
            base="/api/tasks/"+task["id"]
            office.dispatch("POST",base+"/assign",{"agent":"documental"})
            result=office.dispatch("POST",base+"/run",{})
            self.assertEqual(result["state"],"awaiting_review")
            self.assertEqual(result["result"]["context"][0]["id"],k)
            office.dispatch("POST",base+"/review",{"approve":True,"comment":"Teste"})
            a=office.dispatch("POST",base+"/knowledge",{})
            self.assertEqual(a,office.dispatch("POST",base+"/knowledge",{}))
            office.dispatch("POST","/api/brain/approve",{"scope":"documental","id":a["id"]})
            self.assertTrue(any(r["id"]==a["id"] for r in office.dispatch("GET","/api/brain?scope=documental")))
        finally:
            office.brain.close()
        office=Office(postgres_dsn=dsn)
        try:
            self.assertEqual(office.get_task(task["id"])["state"],"approved")
            self.assertEqual(len([e for e in office.dispatch("GET","/api/events") if e["task_id"]==task["id"]]),5)
        finally:
            office.brain.close()
