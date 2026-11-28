import os
import unittest
from uuid import uuid4
from fctia.persistence.postgres import PostgresOffice
from fctia.security.directory import Directory
from fctia.security.institutional_api import InstitutionalAPI
from fctia.runtime.paperclip_runner import execute_issue

class FixtureVerifier:
    def verify_identity(self,token):
        return "https://fixture.invalid",token

@unittest.skipUnless(os.getenv("FCTIA_TEST_DSN"),"Disposable PostgreSQL required")
class PaperclipIntegration(unittest.TestCase):
    def test_four_profiles(self):
        db=PostgresOffice(os.environ["FCTIA_TEST_DSN"])
        try:
            directory=Directory(db)
            api=InstitutionalAPI(FixtureVerifier(),db)
            unit=directory.create_unit(str(uuid4()),"Experimental","setor")
            issuer="https://fixture.invalid"
            manager=str(uuid4())
            manager_id=directory.create_user(issuer,manager,"Manager")
            company=str(uuid4())
            cases=[
                ("coordenador","planejamento",{"objetivo":"Teste","etapas":["Preparar"]}),
                ("executivo","briefing",{"itens":["Teste"]}),
                ("documental","minuta_oficio",{"destinatario":"Teste","assunto":"Teste","texto":"Teste"}),
                ("operacional","classificar_solicitacao",{"descricao":"Teste"})
            ]
            for profile,skill,payload in cases:
                with self.subTest(profile=profile):
                    for role in ("secretaria","direcao"):
                        directory.grant(manager_id,unit,role,profile)
                    subject=str(uuid4())
                    principal=directory.create_user(issuer,subject,profile)
                    directory.grant(principal,unit,"agente",profile)
                    agent,issue=str(uuid4()),str(uuid4())
                    args={"unit":unit,"scope":profile,"role":"secretaria"}
                    task=api.dispatch(manager,"POST","/api/unit/create",{**args,"title":"Fixture","skill":skill,"payload":{"synthetic":True,**payload}})["id"]
                    direction={**args,"role":"direcao","id":task}
                    api.dispatch(manager,"POST","/api/unit/transition",{**direction,"operation":"assign"})
                    api.dispatch(manager,"POST","/api/paperclip/bind",{**direction,"company_id":company,"issue_id":issue,"agent_id":agent})
                    office=lambda path,data:api.dispatch(subject,"POST",path,data)
                    remote=lambda path:{"id":issue,"companyId":company,"assigneeAgentId":agent,"status":"todo"}
                    with self.assertRaises(PermissionError):
                        execute_issue(office,remote,unit,profile,company,issue,str(uuid4()))
                    first=execute_issue(office,remote,unit,profile,company,issue,agent)
                    self.assertEqual(first["office_state"],"awaiting_review")
                    self.assertTrue(first["requires_human_review"])
                    second=execute_issue(office,remote,unit,profile,company,issue,agent)
                    self.assertEqual(second["office_state"],"awaiting_review")
                    api.dispatch(manager,"POST","/api/unit/transition",{**direction,"operation":"review","approve":True,"comment":"Fixture reviewed"})
                    third=execute_issue(office,remote,unit,profile,company,issue,agent)
                    self.assertEqual(third["office_state"],"approved")
                    self.assertFalse(third["requires_human_review"])
                    with db.transaction() as conn:
                        self.assertEqual(conn.execute("SELECT count(*) AS n FROM office_runtime.events WHERE task_id=%s AND action='run'",(task,)).fetchone()["n"],1)
                    directory.revoke(principal,unit,"agente",profile)
                    with self.assertRaises(PermissionError):
                        execute_issue(office,remote,unit,profile,company,issue,agent)
        finally:
            db.close()
