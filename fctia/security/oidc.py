"""OIDC bearer verification for an approved institutional access-token issuer.
No assumed UNESP endpoints. Map verified (issuer, subject) server-side; no role claims trusted.
"""
from .policy import Principal, ROLE_ACTIONS

class OIDCVerifier:
    def __init__(self, issuer, audience, jwks_url, mapping):
        from urllib.parse import urlparse
        from jwt import PyJWKClient
        for url in (issuer,jwks_url):
            p=urlparse(url)
            if p.scheme!="https" or not p.hostname or p.username or p.password:
                raise ValueError("Approved HTTPS OIDC configuration required")
        if not audience:
            raise ValueError("Audience required")
        self.issuer,self.audience,self.mapping=issuer,audience,mapping
        self.keys=PyJWKClient(jwks_url,timeout=5)
    def verify_identity(self, token):
        import jwt
        key=self.keys.get_signing_key_from_jwt(token)
        claims=jwt.decode(token,key.key,algorithms=["RS256"],issuer=self.issuer,audience=self.audience,
                          options={"require":["exp","iss","aud","sub","iat"]})
        if not isinstance(claims["sub"],str) or not claims["sub"]:
            raise PermissionError("Invalid subject")
        return claims["iss"],claims["sub"]

    def verify(self, token):
        issuer,subject=self.verify_identity(token)
        entry=self.mapping.get((issuer,subject))
        if not entry or entry["role"] not in ROLE_ACTIONS:
            raise PermissionError("Institutional identity not provisioned")
        return Principal(issuer,subject,entry["role"],frozenset(entry["scopes"]))
