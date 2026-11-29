"""Deny-by-default authorization policy for a future authenticated service.
Principals must be constructed only after verified identity and server-side mapping.
Not wired to the single-user laboratory HTTP server.
"""
from dataclasses import dataclass

ROLE_ACTIONS = {
    "direcao": frozenset({"task.read","task.create","task.assign","task.review","brain.read","brain.approve","brain.index"}),
    "secretaria": frozenset({"task.read","task.create","brain.read","brain.propose"}),
    "servicos": frozenset({"task.read","task.create","brain.read","brain.propose"}),
    "auditoria": frozenset({"task.read","audit.read","brain.read"}),
    "indexador": frozenset({"brain.index"}),
    "agente": frozenset({"task.read","task.run","brain.read"}),
}
@dataclass(frozen=True)
class Principal:
    issuer: str
    subject: str
    role: str
    scopes: frozenset

def authorize(principal, action, scope):
    if not isinstance(principal,Principal) or not principal.issuer or not principal.subject:
        raise PermissionError("Unverified identity")
    if not scope or scope not in principal.scopes or action not in ROLE_ACTIONS.get(principal.role,()):
        raise PermissionError("Access denied")
    return True
