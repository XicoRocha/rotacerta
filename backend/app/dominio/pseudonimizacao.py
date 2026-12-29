"""US12 — o nome do utente nunca é guardado: só um pseudónimo estável."""
import hashlib

from .. import config   # o sal é lido a cada chamada: em produção é definido no arranque (main.py)


def pseudonimo(nome: str, morada: str) -> str:
    """Devolve um código curto e estável (ex.: 'U-3fa1c09b') para o mesmo utente.

    Usa nome + morada para distinguir homónimos. Não é reversível sem o sal.
    """
    base = f"{config.SAL_PSEUDONIMO}|{nome.strip().lower()}|{morada.strip().lower()}"
    return "U-" + hashlib.sha256(base.encode("utf-8")).hexdigest()[:8]


def chave_utente(nome: str) -> str:
    """Código só do nome (sem morada), para lembrar a casa do mesmo utente de um dia para o outro (US20).

    Também não é reversível sem o sal e nunca é mostrado. Dois homónimos têm a mesma chave, por isso a
    memória por utente só é usada quando o número de porta também coincide.
    """
    base = f"{config.SAL_PSEUDONIMO}|utente|{' '.join(nome.strip().lower().split())}"
    return hashlib.sha256(base.encode("utf-8")).hexdigest()[:16]
