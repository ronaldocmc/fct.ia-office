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
