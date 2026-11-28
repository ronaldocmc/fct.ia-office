import unittest
import threading
import http.client
import json
from http.server import HTTPServer
from fctia.security.institutional_server import handler

class FixtureAPI:
    def dispatch(self,token,method,path,data):
        if token!="fixture":
            raise PermissionError()
        if path=="/api/contexts" and method=="GET":
            return []
        if path=="/api/brain/dashboard" and method=="POST":
            return {"current":0}
        raise LookupError()

class InstitutionalHTTPTests(unittest.TestCase):
    def setUp(self):
        self.server=HTTPServer(("127.0.0.1",0),handler(FixtureAPI(),"127.0.0.1"))
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
        self.addCleanup(self.stop)
    def stop(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
    def request(self,path,method="GET",headers=None,body=None):
        conn=http.client.HTTPConnection("127.0.0.1",self.server.server_port,timeout=5)
        try:
            conn.request(method,path,body=body,headers={"Host":"127.0.0.1",**(headers or {})})
            res=conn.getresponse()
            return res.status,dict(res.getheaders()),res.read()
        finally:
            conn.close()
    def test_assets(self):
        for path in ("/brain","/brain.js","/admin.css"):
            status,headers,body=self.request(path)
            self.assertEqual(status,200)
            self.assertTrue(body)
            self.assertEqual(headers["Cache-Control"],"no-store")
            self.assertIn("frame-ancestors 'none'",headers["Content-Security-Policy"])
    def test_authentication(self):
        self.assertEqual(self.request("/api/contexts")[0],401)
        self.assertEqual(self.request("/api/contexts",headers={"Authorization":"Bearer invalid"})[0],403)
        status,_,body=self.request("/api/contexts",headers={"Authorization":"Bearer fixture"})
        self.assertEqual(status,200)
        self.assertEqual(json.loads(body),[])
    def test_origin_and_host(self):
        for headers in ({"Host":"evil.invalid"},{"Origin":"https://evil.invalid"}):
            self.assertEqual(self.request("/brain",headers=headers)[0],403)
    def test_dashboard_and_malformed_payload(self):
        headers={"Authorization":"Bearer fixture","Content-Type":"application/json"}
        self.assertEqual(self.request("/api/brain/dashboard","POST",headers,"{}")[0],200)
        self.assertEqual(self.request("/api/brain/dashboard","POST",headers,"{")[0],400)
    def test_unknown_route(self):
        self.assertEqual(self.request("/api/unknown",headers={"Authorization":"Bearer fixture"})[0],404)
