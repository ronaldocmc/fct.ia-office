import unittest
from uuid import uuid4
from fctia.deploy.adapter_plan import build_plan
from fctia.deploy.paperclip_reconcile import reconcile

class Remote:
    def __init__(self,link,status):
        self.issue={"id":link["issue_id"],"companyId":link["company_id"],
            "assigneeAgentId":link["agent_id"],"status":status,"statusVersion":1}
        self.writes=[]
    def call(self,method,path,payload=None):
        if method=="PATCH":
            self.writes.append(payload)
            self.issue.update(payload)
        return dict(self.issue)

class ReconcileTest(unittest.TestCase):
    def setUp(self):
        self.link={key:str(uuid4()) for key in ("task_id","issue_id","company_id","agent_id")}
        self.link["state"]="approved"
        self.office=lambda task:dict(self.link)
    def run_sync(self,remote,**kw):
        return reconcile(self.office,remote,self.link["task_id"],**kw)
    def test_approved_only(self):
        remote=Remote(self.link,"in_review")
        self.assertEqual(self.run_sync(remote)["target"],"done")
        self.assertEqual(remote.writes,[])
        with self.assertRaises(PermissionError):
            self.run_sync(remote,apply=True)
        self.assertTrue(self.run_sync(remote,apply=True,quiescent=True)["applied"])
        self.assertFalse(self.run_sync(remote,apply=True,quiescent=True)["applied"])
        self.assertEqual(remote.writes,[{"status":"done"}])
    def test_review_never_closed(self):
        self.link["state"]="awaiting_review"
        remote=Remote(self.link,"in_progress")
        result=self.run_sync(remote,apply=True,quiescent=True)
        self.assertEqual(result["target"],"in_review")
        self.assertFalse(result["applied"])
        self.assertEqual(remote.writes,[])
        remote.issue["status"]="in_review"
        self.assertFalse(self.run_sync(remote,apply=True,quiescent=True)["applied"])
    def test_wrong_assignment(self):
        remote=Remote(self.link,"in_review")
        remote.issue["assigneeAgentId"]=str(uuid4())
        with self.assertRaises(PermissionError):
            self.run_sync(remote,apply=True,quiescent=True)
        self.assertEqual(remote.writes,[])
    def test_changed_state(self):
        remote=Remote(self.link,"in_review")
        calls=[]
        def office(task):
            calls.append(task)
            return {**self.link,"state":"approved" if len(calls)==1 else "awaiting_review"}
        with self.assertRaises(RuntimeError):
            reconcile(office,remote,self.link["task_id"],True,True)
        self.assertEqual(remote.writes,[])
    def test_adapter_plan(self):
        result=build_plan(str(uuid4()),str(uuid4()),"/opt/fctia","/usr/bin/python3")
        agents=result["agents"]
        self.assertEqual(len({a["id"] for a in agents}),4)
        self.assertEqual({a["profile"] for a in agents},{"coordenador","executivo","documental","operacional"})
        for agent in agents:
            self.assertFalse(agent["activationAllowed"])
            self.assertFalse(agent["runtimeConfig"]["heartbeat"]["enabled"])
            self.assertNotIn("FCTIA_AGENT_ACCESS_TOKEN",agent["adapterConfig"]["env"])
        with self.assertRaises(ValueError):
            build_plan(str(uuid4()),str(uuid4()),"relative","/usr/bin/python3")
