"""US12 — o nome do utente nunca é guardado: só um pseudónimo estável."""
import hashlib

from ..config import SAL_PSEUDONIMO


def pseudonimo(nome: str, morada: str) -> str:
    """Devolve um código curto e estável (ex.: 'U-3fa1c09b') para o mesmo utente.

    Usa nome + morada para distinguir homónimos. Não é reversível sem o sal.
    """
    base = f"{SAL_PSEUDONIMO}|{nome.strip().lower()}|{morada.strip().lower()}"
    return "U-" + hashlib.sha256(base.encode("utf-8")).hexdigest()[:8]
