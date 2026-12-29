"""Análise de robustez da distribuição (Sprint 3, secção 8.5 do documento).

Gera dias FICTÍCIOS com N serviços e M motoristas, distribui-os pela API (base de dados em memória)
e mede: tempo de distribuição, serviços atribuídos, desequilíbrio entre motoristas e km.

python ferramentas/analise_robustez.py            -> escreve docs/sprint3/analise_robustez.md
"""
import random
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from fastapi.testclient import TestClient  # noqa: E402

from backend.app.dominio.geocodificacao import FREGUESIAS  # noqa: E402
from backend.app.main import criar_app  # noqa: E402

DESTINOS = ["Hospital de São João", "Hospital Santos Silva", "IPO Porto", "Hospital da Prelada",
            "Clínica de Hemodiálise Gaia Sul"]
RUAS = ["Rua das Acácias", "Rua do Moinho", "Travessa da Fonte", "Rua dos Pinheiros", "Rua da Escola",
        "Rua do Calvário", "Avenida da Igreja", "Rua das Flores", "Rua do Souto", "Rua da Bouça"]
TURNOS = ["07:00-15:00", "08:00-16:00", "09:00-17:00", "12:00-20:00"]
CENARIOS = [(25, 4), (50, 6), (100, 8), (100, 10), (100, 12), (150, 14)]


def listagem(n, semente):
    r = random.Random(semente)
    linhas = ["data;processo;utente;rua;porta;andar;codigo_postal;freguesia;origem;destino;hora_recolha;"
              "hora_consulta;regresso;hora_regresso;mobilidade;acompanhante"]
    for i in range(n):
        consulta = r.randint(8 * 4, 16 * 4) * 15            # 08:00 a 16:00, de 15 em 15 min
        volta = r.random() < 0.7
        regresso = min(consulta + r.randint(4, 12) * 15, 19 * 60)
        mob = r.choices(["sentado", "cadeira", "maca"], [80, 12, 8])[0]
        linhas.append(";".join([
            "04/12/2026", str(5000 + i), f"Utente Fictício {i:03d}", r.choice(RUAS), str(r.randint(1, 250)), "",
            f"4400-{100 + i % 900:03d}", r.choice(list(FREGUESIAS)), "casa", r.choice(DESTINOS), "",
            f"{consulta // 60:02d}:{consulta % 60:02d}", "Sim" if volta else "Não",
            f"{regresso // 60:02d}:{regresso % 60:02d}" if volta else "", mob, "Sim" if r.random() < 0.1 else "Não"]))
    return ("\n".join(linhas) + "\n").encode("utf-8")


def cenario(n, m, semente=2026):
    c = TestClient(criar_app(":memory:"))
    c.post("/api/auth/primeiro-administrador", json={"utilizador": "admin", "nome": "Análise", "palavra_passe": "analise-123"})
    c.put("/api/viaturas", json={"viaturas": [{"matricula": f"VDTD {k:02d}", "capacidade": 4} for k in range(1, m + 1)]})
    c.put("/api/horario-semanal", json={"motoristas": [
        {"motorista": f"Motorista {k:02d}", "viatura": f"VDTD {k:02d}", "dias": [TURNOS[k % 4]] * 5 + ["", ""]}
        for k in range(1, m + 1)]})
    r = c.post("/api/listagens", files={"ficheiro": ("dia.csv", listagem(n, semente), "text/csv")}).json()
    rnd = random.Random(semente)
    for p in c.get(f"/api/listagens/{r['id']}/pontos").json():   # moradas "confirmadas" perto do centro da freguesia
        c.patch(f"/api/pontos/{p['id']}", json={"lat": p["lat"] + rnd.uniform(-0.01, 0.01),
                                                 "lon": p["lon"] + rnd.uniform(-0.01, 0.01)})
    t0 = time.perf_counter()
    d = c.post(f"/api/listagens/{r['id']}/distribuir", json={}).json()
    segundos = time.perf_counter() - t0
    pernas = r["n_pernas"]
    atribuidas = pernas - len(d["por_atribuir"])
    km = sum(x.get("km", 0) or 0 for x in d["rotas"])
    return {"servicos": n, "pernas": pernas, "motoristas": m, "tempo": segundos, "atribuidas": atribuidas,
            "desequilibrio": d["desequilibrio_min"], "dentro": d["dentro_do_limite"], "km": km}


def main():
    resultados = []
    for n, m in CENARIOS:
        x = cenario(n, m)
        resultados.append(x)
        print(f"{n} serviços / {m} motoristas: {x['tempo']:.1f} s, {x['atribuidas']}/{x['pernas']} viagens, "
              f"desequilíbrio {x['desequilibrio']} min, {x['km']:.0f} km", flush=True)
    linhas = ["| Serviços | Viagens | Motoristas | Tempo de distribuição | Viagens atribuídas | Desequilíbrio | Dentro do limite (45 min) | km (estimados) |",
              "|---:|---:|---:|---:|---:|---:|:---:|---:|"]
    for x in resultados:
        linhas.append(f"| {x['servicos']} | {x['pernas']} | {x['motoristas']} | {x['tempo']:.1f} s | "
                      f"{x['atribuidas']} ({100 * x['atribuidas'] / x['pernas']:.0f}%) | {x['desequilibrio']} min | "
                      f"{'Sim' if x['dentro'] else 'Não'} | {x['km']:.0f} |")
    saida = RAIZ / "docs" / "sprint3" / "analise_robustez.md"
    saida.write_text("# Análise de robustez da distribuição (dados fictícios)\n\n"
                     "Gerado por `ferramentas/analise_robustez.py`: dias fictícios com consultas entre as 08:00 e as 16:00, "
                     "70% com regresso, 8% em maca (2 lugares), viaturas de 4 lugares, motoristas em turnos de 8 h "
                     "(07–15, 08–16, 09–17, 12–20). Tempo máximo por distribuição: 20 s (pára antes se já estiver equilibrado).\n\n"
                     + "\n".join(linhas) + "\n", encoding="utf-8")
    print("->", saida)


if __name__ == "__main__":
    main()
