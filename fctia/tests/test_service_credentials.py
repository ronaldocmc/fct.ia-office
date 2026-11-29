import unittest
from fctia.security.service_credentials import RenewableToken,fetch_token
from fctia.deploy.oidc_qualify import qualify

class ServiceCredentialsTests(unittest.TestCase):
    def test_cache_and_renewal(self):
        now=[0]
        calls=[]
        def acquire():
            calls.append(1)
            return {"access_token":str(len(calls)),"token_type":"Bearer","expires_in":120}
        token=RenewableToken(acquire,lambda:now[0])
        self.assertEqual(token(),"1")
        now[0]=59
        self.assertEqual(token(),"1")
        now[0]=60
        self.assertEqual(token(),"2")
        self.assertEqual(len(calls),2)

    def test_failed_renewal_does_not_reuse_old_token(self):
        now=[0]
        responses=iter([{"access_token":"first","token_type":"Bearer","expires_in":120}])
        token=RenewableToken(lambda:next(responses),lambda:now[0])
        self.assertEqual(token(),"first")
        now[0]=60
        with self.assertRaises(StopIteration):
            token()
        self.assertIsNone(token.token)

    def test_invalid_token_response(self):
        for response in ({}, {"access_token":"a b","token_type":"Bearer","expires_in":120},
                         {"access_token":"abc","token_type":"Basic","expires_in":120},
                         {"access_token":"abc","token_type":"Bearer","expires_in":1}):
            with self.subTest(response=response):
                with self.assertRaises(ValueError):
                    RenewableToken(lambda:response)()

    def test_unsafe_endpoint(self):
        for endpoint in ("http://example.invalid/token","https://user:pass@example.invalid/token",
                         "https://example.invalid/token?secret=x"):
            with self.assertRaises(ValueError):
                fetch_token(endpoint,"id","secret")

    def test_exact_service_memberships(self):
        target={"unit":"11111111-1111-4111-8111-111111111111","scope":"documental"}
        valid={**target,"role":"indexador"}
        self.assertTrue(qualify(lambda *_:[valid],[target])["passed"])
        for rows in ([],[valid,{**target,"role":"direcao"}],
                     [valid,{**valid,"scope":"executivo"}]):
            with self.assertRaises(PermissionError):
                qualify(lambda *_:rows,[target])
