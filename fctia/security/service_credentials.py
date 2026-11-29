"""Administrator-configured OAuth service credential provider; never logs tokens."""
import base64
import json
import os
import time
from pathlib import Path
from urllib.parse import urlencode, urlsplit, quote_plus
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError("Token endpoint redirects prohibited")

def fetch_token(endpoint,client_id,secret,scope=None):
    url=urlsplit(endpoint)
    if url.scheme!="https" or not url.hostname or url.username or url.password or url.query or url.fragment:
        raise ValueError("Explicit HTTPS token endpoint required")
    if not client_id or not secret:
        raise ValueError("Service client credentials required")
    form={"grant_type":"client_credentials"}
    if scope:
        form["scope"]=scope
    basic=base64.b64encode((quote_plus(client_id)+":"+quote_plus(secret)).encode()).decode()
    request=Request(endpoint,data=urlencode(form).encode(),headers={
        "Authorization":"Basic "+basic,
        "Content-Type":"application/x-www-form-urlencoded",
        "Accept":"application/json"},method="POST")
    try:
        with build_opener(ProxyHandler({}),NoRedirect()).open(request,timeout=10) as response:
            raw=response.read(65537)
        if len(raw)>65536:
            raise ValueError("Token response too large")
        return json.loads(raw)
    except Exception:
        raise RuntimeError("Token acquisition failed") from None

class RenewableToken:
    def __init__(self,acquire,clock=time.monotonic):
        self.acquire=acquire
        self.clock=clock
        self.token=None
        self.refresh_at=0

    def __call__(self):
        now=self.clock()
        if self.token is not None and now<self.refresh_at:
            return self.token
        self.token=None
        started=now
        response=self.acquire()
        if not isinstance(response,dict):
            raise ValueError("Invalid token response")
        token=response.get("access_token")
        expires=response.get("expires_in")
        kind=response.get("token_type")
        if not isinstance(token,str) or not token or len(token)>16000 or not token.isascii() or any(c.isspace() or ord(c)<33 or ord(c)==127 for c in token):
            raise ValueError("Invalid access token")
        if not isinstance(kind,str) or kind.lower()!="bearer" or type(expires) is not int or not 60<=expires<=86400:
            raise ValueError("Invalid token lifetime or type")
        refresh_at=started+expires-min(60,expires/2)
        if self.clock()>=refresh_at:
            raise ValueError("Token lifetime insufficient")
        self.token=token
        self.refresh_at=refresh_at
        return token

def provider(env=None):
    env=os.environ if env is None else env
    mode=env.get("FCTIA_INDEX_AUTH_MODE","static")
    directory=Path(env["CREDENTIALS_DIRECTORY"])
    if mode=="static":
        def static():
            token=(directory/"access-token").read_text(encoding="utf-8").strip()
            if not token or len(token)>16000 or not token.isascii() or any(c.isspace() or ord(c)<33 or ord(c)==127 for c in token):
                raise ValueError("Invalid service credential")
            return token
        return static
    if mode!="client_credentials":
        raise ValueError("Unknown service authentication mode")
    endpoint=env["FCTIA_OIDC_TOKEN_ENDPOINT"]
    client_id=env["FCTIA_OIDC_CLIENT_ID"]
    secret=(directory/"client-secret").read_text(encoding="utf-8").strip()
    scope=env.get("FCTIA_OIDC_TOKEN_SCOPE")
    return RenewableToken(lambda:fetch_token(endpoint,client_id,secret,scope))
