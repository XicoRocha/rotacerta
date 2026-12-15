"""Repor a palavra-passe de um administrador que se esqueceu dela (US12/NF03).

Só funciona no computador onde está a base de dados do RotaCerta (quem lá chega já tem acesso ao ficheiro).
Uso, na pasta do projeto:
    python ferramentas/repor_administrador.py              (lista os administradores)
    python ferramentas/repor_administrador.py francisco    (pede a palavra-passe nova)
"""
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app import autenticacao, config  # noqa: E402
from backend.app.dados.bd import ligar  # noqa: E402


def main():
    con = ligar(config.CAMINHO_BD)
    admins = con.execute("SELECT utilizador, nome, ativo FROM utilizador WHERE perfil='administrador' ORDER BY utilizador").fetchall()
    if len(sys.argv) < 2:
        print("Administradores:", ", ".join(f"{a['utilizador']} ({a['nome']}{'' if a['ativo'] else ', desativado'})" for a in admins) or "nenhum")
        print("Para repor: python ferramentas/repor_administrador.py <utilizador>")
        return
    u = con.execute("SELECT id FROM utilizador WHERE utilizador=? AND perfil='administrador'", (sys.argv[1],)).fetchone()
    if not u:
        sys.exit(f"Não há nenhum administrador «{sys.argv[1]}».")
    nova = getpass.getpass("Palavra-passe nova (pelo menos 8 caracteres): ")
    if nova != getpass.getpass("Repetir: "):
        sys.exit("As duas palavras-passe não são iguais. Nada foi mudado.")
    try:
        autenticacao.validar_segredo("administrador", nova)
    except autenticacao.ErroAutenticacao as e:
        sys.exit(f"Recusada: {e}.")
    con.execute("UPDATE utilizador SET segredo=?, ativo=1, tentativas=0, bloqueado_ate=NULL WHERE id=?",
                (autenticacao.hash_segredo(nova), u["id"]))
    con.execute("DELETE FROM sessao WHERE utilizador_id=?", (u["id"],))
    con.commit()
    print("Palavra-passe reposta. Já pode entrar no RotaCerta.")


if __name__ == "__main__":
    main()
