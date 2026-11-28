"""Loopback-only institutional experiment; do not publish before security qualification."""
import json
import os
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from .oidc import OIDCVerifier
from .institutional_api import InstitutionalAPI
from fctia.persistence.postgres import PostgresOffice

ASSETS=Path(__file__).resolve().parent.parent/"web"/"institutional"

def handler(api,authority):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass
        def reply(self,status,body,mime="application/json; charset=utf-8"):
            if not isinstance(body,bytes):
                body=json.dumps(body,ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type",mime)
            self.send_header("Content-Length",str(len(body)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Content-Security-Policy","default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(body)
        def handle_request(self):
            if self.headers.get("Host")!=authority or self.headers.get("Origin") not in (None,"http://"+authority):
                return self.reply(403,{"error":"Origin or host denied"})
            assets={"/brain":("brain.html","text/html"),"/brain.js":("brain.js","application/javascript"),"/":("index.html","text/html"),"/admin.js":("admin.js","application/javascript"),"/admin.css":("admin.css","text/css")}
            if self.command=="GET" and self.path in assets:
                file,mime=assets[self.path]
                return self.reply(200,(ASSETS/file).read_bytes(),mime+"; charset=utf-8")
            auth=self.headers.get("Authorization","")
            if not auth.startswith("Bearer ") or len(auth)>16384:
                return self.reply(401,{"error":"Authentication required"})
            try:
                data=None
                if self.command=="POST":
                    length=int(self.headers.get("Content-Length","0"))
                    if not 0<length<=65536 or self.headers.get_content_type()!="application/json":
                        return self.reply(400,{"error":"Invalid request"})
                    data=json.loads(self.rfile.read(length))
                result=api.dispatch(auth[7:],self.command,self.path,data)
                return self.reply(200,result)
            except PermissionError:
                return self.reply(403,{"error":"Access denied"})
            except LookupError:
                return self.reply(404,{"error":"Not found"})
            except (ValueError,TypeError,KeyError):
                return self.reply(400,{"error":"Invalid input"})
            except Exception:
                return self.reply(500,{"error":"Operation failed"})
        do_GET=handle_request
        do_POST=handle_request
    return Handler

def main():
    port=int(os.getenv("FCTIA_INSTITUTIONAL_PORT","8766"))
    verifier=OIDCVerifier(os.environ["FCTIA_OIDC_ISSUER"],os.environ["FCTIA_OIDC_AUDIENCE"],os.environ["FCTIA_OIDC_JWKS"],{})
    model=None
    if os.getenv("FCTIA_EMBEDDING_DIR"):
        from fctia.brain.embeddings import LocalEmbeddings
        from fctia.brain.model_integrity import verify_model
        verify_model(os.environ["FCTIA_EMBEDDING_DIR"],os.environ["FCTIA_EMBEDDING_REVISION"])
        model=LocalEmbeddings(os.environ["FCTIA_EMBEDDING_DIR"],os.environ["FCTIA_EMBEDDING_REVISION"])
    repo=PostgresOffice(os.environ["FCTIA_INSTITUTIONAL_DSN"])
    try:
        server=HTTPServer(("127.0.0.1",port),handler(InstitutionalAPI(verifier,repo,model),f"127.0.0.1:{port}"))
        try: server.serve_forever()
        finally: server.server_close()
    finally: repo.close()

if __name__=="__main__":
    main()
