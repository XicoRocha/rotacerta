"""US12 — pseudónimo estável do utente.

Decisão do Sprint 3: o motorista vê o nome de quem vai buscar (reconhecer o utente à porta e na clínica).
O nome fica só nos serviços do dia e é apagado no dia seguinte (servicos.apagar_nomes_antigos); os registos
de longo prazo (memória das casas, relatórios, cópias de segurança) usam apenas os códigos abaixo."""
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


def nome_para_motorista(nome: str) -> str:
    """O nome tal como vem na listagem, só com os espaços arrumados (máx. 80 caracteres)."""
    return " ".join(nome.split())[:80] or None
