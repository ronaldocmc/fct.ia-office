import unittest
from fctia.brain.context import ContextProvider
from fctia.runtime.skills import execute
from fctia.security.policy import Principal, authorize

class BrainStub:
    def search(self,scope,query):
        return [{"id":"fixture","source":"fixture-source","content":"Procedimento experimental"}] if scope=="documental" else []

class ContextPolicyTests(unittest.TestCase):
    def test_context_scope(self):
        c=ContextProvider(BrainStub())
        self.assertEqual(len(c.retrieve("documental","Procedimento",{"synthetic":True})),1)
        self.assertEqual(c.retrieve("executivo","Procedimento",{"synthetic":True}),[])
        with self.assertRaises(ValueError):
            c.retrieve("documental","Procedimento",{})
    def test_skill_draft(self):
        context=ContextProvider(BrainStub()).retrieve("documental","Procedimento",{"synthetic":True})
        r=execute("minuta_oficio",{"synthetic":True,"destinatario":"Teste","assunto":"Teste","texto":"Teste"},context)
        self.assertTrue(r["requires_human_review"])
        self.assertFalse(r["external_action"])
        self.assertEqual(r["context"][0]["id"],"fixture")
    def test_rbac(self):
        p=Principal("https://test.invalid","test","secretaria",frozenset({"documental"}))
        self.assertTrue(authorize(p,"task.create","documental"))
        for action,scope in [("task.review","documental"),("task.create","executivo")]:
            with self.assertRaises(PermissionError):
                authorize(p,action,scope)
        with self.assertRaises(PermissionError):
            authorize(None,"task.read","documental")
