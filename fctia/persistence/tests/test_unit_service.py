import os
import unittest
from uuid import uuid4
from fctia.brain.postgres_store import PostgresBrain
from fctia.security.directory import Directory
from fctia.security.unit_service import UnitService

@unittest.skipUnless(os.getenv("FCTIA_TEST_DSN"),"Dedicated PostgreSQL required")
class UnitIsolation(unittest.TestCase):
    def test_cross_unit_and_revocation(self):
        db=PostgresBrain(os.environ["FCTIA_TEST_DSN"])
        try:
            d=Directory(db)
            s=UnitService(db)
            suffix=str(uuid4())
            a=d.create_unit("A"+suffix,"Unidade A","departamento")
            b=d.create_unit("B"+suffix,"Unidade B","departamento")
            issuer="https://test.invalid"
            subject="user-"+suffix
            user=d.create_user(issuer,subject,"Fixture")
            for role in ("secretaria","direcao","agente"):
                d.grant(user,a,role,"documental")
            k=s.propose(issuer,subject,a,"secretaria","documental","Referência minuta_oficio",True)
            s.approve(issuer,subject,a,"direcao","documental",k)
            self.assertEqual(len(s.list_knowledge(issuer,subject,a,"secretaria","documental")),1)
            with self.assertRaises(PermissionError):
                s.list_knowledge(issuer,subject,b,"secretaria","documental")
            d.grant(user,b,"direcao","documental")
            self.assertEqual(s.list_knowledge(issuer,subject,b,"direcao","documental"),[])
            with self.assertRaises(LookupError):
                s.approve(issuer,subject,b,"direcao","documental",k)
            task=s.create(issuer,subject,a,"secretaria","documental","Teste","minuta_oficio",
                {"synthetic":True,"destinatario":"Teste","assunto":"Teste","texto":"Teste"})
            with self.assertRaises(LookupError):
                s.transition(issuer,subject,b,"direcao","documental",task,"assign")
            with self.assertRaises(PermissionError):
                s.transition(issuer,subject,a,"secretaria","documental",task,"assign")
            s.transition(issuer,subject,a,"direcao","documental",task,"assign")
            s.transition(issuer,subject,a,"agente","documental",task,"run")
            self.assertEqual(s.list_tasks(issuer,subject,a,"direcao","documental")[0]["result"]["context"][0]["id"],k)
            s.transition(issuer,subject,a,"direcao","documental",task,"review",True,"Validado")
            self.assertEqual(s.list_tasks(issuer,subject,b,"direcao","documental"),[])
            d.revoke(user,a,"secretaria","documental")
            with self.assertRaises(PermissionError):
                s.list_knowledge(issuer,subject,a,"secretaria","documental")
            d.set_user_active(user,False)
            with self.assertRaises(PermissionError):
                s.list_tasks(issuer,subject,a,"direcao","documental")
        finally:
            db.close()

    def test_brain_learning_and_sharing(self):
        from fctia.brain.institutional import InstitutionalBrain
        class FixtureModel:
            model_id="fixture-model-v1"
            def encode(self,text,kind):
                return [1.0]+[0.0]*383
        db=PostgresBrain(os.environ["FCTIA_TEST_DSN"])
        try:
            d=Directory(db)
            s=InstitutionalBrain(db,FixtureModel())
            suffix=str(uuid4())
            a=d.create_unit("LA"+suffix,"Origem","departamento")
            b=d.create_unit("LB"+suffix,"Destino","departamento")
            issuer="https://test.invalid"
            subject="learning-"+suffix
            user=d.create_user(issuer,subject,"Fixture")
            for unit in (a,b):
                for role in ("secretaria","direcao","agente"):
                    d.grant(user,unit,role,"documental")
            owner=(issuer,subject,a,"direcao","documental")
            reader=(issuer,subject,b,"agente","documental")
            curator=(issuer,subject,a,"secretaria","documental")
            task=s.create(*curator,"Teste","minuta_oficio",
                {"synthetic":True,"destinatario":"Teste","assunto":"Teste","texto":"Teste"})
            with self.assertRaises(LookupError):
                s.learn(*curator,task,"Referência minuta_oficio")
            s.transition(*owner,task,"assign")
            s.transition(issuer,subject,a,"agente","documental",task,"run")
            s.transition(*owner,task,"review",True,"Validado")
            learned=s.learn(*curator,task,"Referência minuta_oficio")
            ident=learned["id"]
            self.assertFalse(s.learn(*curator,task,"Referência minuta_oficio")["created"])
            self.assertEqual(s.pending(*owner)[0]["task_id"],task)
            self.assertEqual(s.index_batch(*owner)["indexed"],0)
            with self.assertRaises(LookupError):
                s.share(*owner,ident,b,"documental","grant")
            s.approve(*owner,ident)
            self.assertEqual(s.index_batch(*owner)["indexed"],1)
            self.assertEqual(s.index_batch(*owner)["indexed"],0)
            self.assertEqual(s.semantic(*reader,"referência"),[])
            self.assertTrue(s.share(*owner,ident,b,"documental","grant")["changed"])
            self.assertFalse(s.share(*owner,ident,b,"documental","grant")["changed"])
            self.assertEqual(s.semantic(*reader,"referência")[0]["id"],ident)
            self.assertEqual(s.list_knowledge(*reader)[0]["id"],ident)
            with self.assertRaises(PermissionError):
                s.share(*reader,ident,a,"executivo","grant")
            with self.assertRaises(LookupError):
                s.share(issuer,subject,b,"direcao","documental",ident,a,"executivo","grant")
            self.assertTrue(s.share(*owner,ident,b,"documental","revoke")["changed"])
            self.assertEqual(s.semantic(*reader,"referência"),[])
            self.assertEqual(s.list_knowledge(*reader),[])
        finally:
            db.close()

    def test_versions_and_experiments(self):
        from fctia.brain.institutional import InstitutionalBrain
        class FixtureModel:
            model_id="fixture-m14-v1"
            def encode(self,text,kind):
                return [1.0]+[0.0]*383
        db=PostgresBrain(os.environ["FCTIA_TEST_DSN"])
        try:
            d=Directory(db)
            s=InstitutionalBrain(db,FixtureModel())
            suffix=str(uuid4())
            a=d.create_unit("VA"+suffix,"Versões","departamento")
            b=d.create_unit("VB"+suffix,"Destinatário","departamento")
            issuer="https://test.invalid"
            subject="versions-"+suffix
            user=d.create_user(issuer,subject,"Fixture")
            for unit in (a,b):
                for role in ("secretaria","direcao","agente"):
                    d.grant(user,unit,role,"documental")
            owner=(issuer,subject,a,"direcao","documental")
            curator=(issuer,subject,a,"secretaria","documental")
            target=(issuer,subject,b,"direcao","documental")
            old=s.propose(*curator,"Procedimento fictício versão um",True)
            s.approve(*owner,old)
            s.index_batch(*owner)
            s.share(*owner,old,b,"documental","grant")
            new=s.revise(*curator,old,"Procedimento fictício versão dois",True)["id"]
            self.assertEqual([r["id"] for r in s.list_knowledge(*owner)],[old])
            with self.assertRaises(ValueError):
                s.revise(*curator,old,"Outra revisão",True)
            first=s.evaluate_retrieval(*owner,"Procedimento",{old:3},1)
            self.assertEqual(first["methods"]["semantic"]["precision"],1)
            self.assertEqual(len(s.experiments(*owner)),1)
            self.assertEqual(s.experiments(*target),[])
            with self.assertRaises(PermissionError):
                s.evaluate_retrieval(*curator,"Procedimento",{old:3},1)
            s.approve(*owner,new)
            self.assertEqual([r["id"] for r in s.list_knowledge(*owner)],[new])
            self.assertEqual(s.list_knowledge(*target),[])
            self.assertEqual(s.semantic(*owner,"Procedimento"),[])
            self.assertEqual(s.index_batch(*owner)["indexed"],1)
            self.assertEqual(s.semantic(*owner,"Procedimento")[0]["id"],new)
            with self.assertRaises(ValueError):
                s.evaluate_retrieval(*owner,"Procedimento",{old:3},1)
            second=s.evaluate_retrieval(*owner,"Procedimento",{new:3},1)
            self.assertNotEqual(first["id"],second["id"])
            self.assertEqual(len(s.experiments(*owner)),2)
            self.assertNotIn("rankings",s.experiments(*owner)[0])
            history={r["id"]:r for r in s.history(*owner)}
            self.assertIsNotNone(history[old]["retired_at"])
            self.assertEqual(history[new]["supersedes"],old)
            with db.transaction() as conn:
                record=conn.execute("SELECT evidence FROM office_runtime.retrieval_experiments WHERE id=%s",(first["id"],)).fetchone()
                self.assertEqual(record["evidence"]["rankings"]["semantic"],[old])
                self.assertEqual(record["evidence"]["relevance"],{old:3})
        finally:
            db.close()

    def test_all_four_profiles_retrieve_own_knowledge(self):
        from fctia.brain.institutional import InstitutionalBrain
        class FixtureModel:
            model_id="fixture-four-v1"
            def encode(self,text,kind):
                return [1.0]+[0.0]*383
        db=PostgresBrain(os.environ["FCTIA_TEST_DSN"])
        try:
            d=Directory(db)
            model=FixtureModel()
            if os.getenv("FCTIA_REAL_EMBEDDING_DIR"):
                from fctia.brain.embeddings import LocalEmbeddings
                from fctia.brain.model_integrity import verify_model
                directory=os.environ["FCTIA_REAL_EMBEDDING_DIR"]
                revision=os.environ["FCTIA_REAL_EMBEDDING_REVISION"]
                verify_model(directory,revision)
                model=LocalEmbeddings(directory,revision)
            s=InstitutionalBrain(db,model)
            suffix=str(uuid4())
            a=d.create_unit("FA"+suffix,"Quatro agentes","departamento")
            issuer="https://test.invalid"
            subject="four-"+suffix
            user=d.create_user(issuer,subject,"Fixture")
            fixtures=[
                ("coordenador","planejamento",{"objetivo":"Teste","etapas":["Etapa"]}),
                ("executivo","minuta_email",{"destinatario":"Teste","assunto":"Teste","texto":"Teste"}),
                ("documental","minuta_oficio",{"destinatario":"Teste","assunto":"Teste","texto":"Teste"}),
                ("operacional","classificar_solicitacao",{"descricao":"Teste"})]
            for scope,skill,payload in fixtures:
                for role in ("secretaria","direcao","agente"):
                    d.grant(user,a,role,scope)
                curator=(issuer,subject,a,"secretaria",scope)
                owner=(issuer,subject,a,"direcao",scope)
                agent=(issuer,subject,a,"agente",scope)
                ident=s.propose(*curator,"Referência fictícia "+skill,True)
                s.approve(*owner,ident)
                s.index_batch(*owner)
                task=s.create(*curator,"Teste",skill,{"synthetic":True,**payload})
                s.transition(*owner,task,"assign")
                s.transition(*agent,task,"run")
                result=s.list_tasks(*owner)[0]["result"]
                self.assertEqual([r["id"] for r in result["context"]],[ident])
                s.transition(*owner,task,"review",True,"Validado")
        finally:
            db.close()

    def test_indexer_least_privilege(self):
        from fctia.brain.institutional import InstitutionalBrain
        class FixtureModel:
            model_id="fixture-indexer-v1"
            def encode(self,text,kind):
                return [1.0]+[0.0]*383
        db=PostgresBrain(os.environ["FCTIA_TEST_DSN"])
        try:
            d=Directory(db)
            s=InstitutionalBrain(db,FixtureModel())
            suffix=str(uuid4())
            a=d.create_unit("IA"+suffix,"Origem","departamento")
            b=d.create_unit("IB"+suffix,"Outra unidade","departamento")
            issuer="https://test.invalid"
            human="human-"+suffix
            service="index-"+suffix
            user=d.create_user(issuer,human,"Human")
            worker=d.create_user(issuer,service,"Indexer")
            for role in ("secretaria","direcao"):
                d.grant(user,a,role,"documental")
            d.grant(worker,a,"indexador","documental")
            owner=(issuer,human,a,"direcao","documental")
            curator=(issuer,human,a,"secretaria","documental")
            idx=(issuer,service,a,"indexador","documental")
            ident=s.propose(*curator,"Conhecimento fictício",True)
            self.assertEqual(s.index_batch(*idx)["indexed"],0)
            s.approve(*owner,ident)
            self.assertEqual(s.index_batch(*idx)["indexed"],1)
            self.assertEqual(s.index_batch(*idx)["indexed"],0)
            for operation,args in (
                (s.dashboard,()),(s.list_knowledge,()),(s.semantic,("teste",)),
                (s.propose,("Teste",True)),(s.approve,(ident,)),
                (s.share,(ident,b,"documental","grant")),
                (s.experiments,()),(s.list_tasks,())):
                with self.subTest(operation=operation.__name__):
                    with self.assertRaises(PermissionError):
                        operation(*idx,*args)
            for other in ((issuer,service,b,"indexador","documental"),
                          (issuer,service,a,"indexador","executivo"),
                          (issuer,service,a,"direcao","documental")):
                with self.assertRaises(PermissionError):
                    s.index_batch(*other)
            d.revoke(worker,a,"indexador","documental")
            with self.assertRaises(PermissionError):
                s.index_batch(*idx)
        finally:
            db.close()
