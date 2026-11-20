"""Gera os ficheiros de exemplo (100% fictícios) usados na demonstração e nos testes.

python ferramentas/gerar_dados_exemplo.py

Nenhum nome, morada ou serviço corresponde a pessoas reais.
"""
import csv
import random
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from backend.app.dominio.geocodificacao import FREGUESIAS  # noqa: E402

PASTA = RAIZ / "dados_exemplo"
DIA = "04/12/2026"
random.seed(2026)

RUAS = ["Rua das Acácias", "Rua do Moinho", "Travessa da Fonte", "Rua dos Pinheiros", "Rua da Escola",
        "Rua do Calvário", "Avenida da Igreja", "Rua das Flores", "Rua do Souto", "Rua da Bouça",
        "Travessa das Lages", "Rua do Outeiro", "Rua da Póvoa", "Rua de Santo André"]
HOSPITAIS = ["Hospital de São João", "Hospital Santos Silva", "IPO Porto", "Hospital da Prelada",
             "Clínica de Hemodiálise Gaia Sul"]
FREG = list(FREGUESIAS)


def morada(i):
    f = random.choice(FREG)
    return f, f"{random.choice(RUAS)} {random.randint(1, 250)}, 4400-{100 + i:03d} {f}"


def hora(m):
    return f"{m // 60:02d}:{m % 60:02d}"


def gerar():
    PASTA.mkdir(exist_ok=True)
    confirmadas, sgtd, decimal = [], [], []

    # ---- SGTD: 24 serviços
    tipos = ["ida_retorno"] * 14 + ["so_ida"] * 4 + ["so_retorno"] * 3 + ["ruido"] + ["maca"] + ["sem_freguesia"]
    random.shuffle(tipos)
    for i, tipo in enumerate(tipos, start=1):
        f, mor = morada(i)
        if tipo == "sem_freguesia":
            mor = f"Rua do Exemplo {i}, 4400-999 Vila Nova de Gaia"
        h = random.choice(HOSPITAIS)
        consulta = random.choice(range(8 * 60 + 30, 11 * 60 + 31, 30))
        linha = {"Viatura": "", "Motorista": "", "Utente": f"Utente Fictício {i:02d}", "Posição": "Sentado",
                 "Origem": f, "Destino": h, "D.H. Ida": f"{DIA} {hora(consulta)}", "Retorno": "Não",
                 "D.H. Retorno": "", "Embarque/Morada": mor}
        if tipo in ("ida_retorno", "maca"):
            linha["Retorno"] = "Sim"
            linha["D.H. Retorno"] = f"{DIA} {hora(consulta + random.choice([90, 120, 150]))}"
        if tipo == "maca":
            linha["Posição"] = "Maca"
        if tipo == "ruido":
            linha["Retorno"] = "Sim"
            linha["D.H. Retorno"] = linha["D.H. Ida"]
        if tipo == "so_retorno":
            linha["Origem"], linha["Destino"] = h, f
            linha["D.H. Ida"] = f"{DIA} {hora(random.choice(range(12 * 60, 15 * 60 + 31, 30)))}"
        sgtd.append(linha)
        # 2 moradas novas (por confirmar) e a sem freguesia ficam fora da memória
        if tipo != "sem_freguesia" and i not in (3, 11):
            confirmadas.append(mor)

    # ---- Decimal: 10 serviços (outro formato de colunas)
    for i in range(25, 35):
        f, mor = morada(i)
        h = random.choice(HOSPITAIS)
        consulta = random.choice(range(9 * 60, 12 * 60 + 1, 30))
        regresso = i % 3 != 0
        decimal.append({"Data": DIA, "Hora Ida": hora(consulta),
                        "Hora Regresso": hora(consulta + 120) if regresso else "",
                        "Nome Utente": f"Utente Fictício {i:02d}",
                        "Mobilidade": "Cadeira de rodas" if i == 27 else "Sentado",
                        "Local Recolha": f, "Local Destino": h, "Morada Embarque": mor,
                        "Regresso (S/N)": "S" if regresso else "N"})
        if i != 30:
            confirmadas.append(mor)

    def escrever(nome, linhas):
        with open(PASTA / nome, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=list(linhas[0]), delimiter=";")
            w.writeheader()
            w.writerows(linhas)

    escrever("sgtd_2026-12-04.csv", sgtd)
    escrever("decimal_2026-12-04.csv", decimal)

    # moradas confirmadas em dias anteriores (memória do sistema), com coordenadas fictícias perto da freguesia
    linhas = []
    for mor in confirmadas:
        f = next(n for n in sorted(FREGUESIAS, key=len, reverse=True) if n in mor)
        lat, lon = FREGUESIAS[f]
        linhas.append({"Morada": mor, "Latitude": round(lat + random.uniform(-.005, .005), 6),
                       "Longitude": round(lon + random.uniform(-.005, .005), 6)})
    escrever("moradas_confirmadas.csv", linhas)

    turnos = [("Motorista A", "VDTD 01", 4, "07:00", "15:00"), ("Motorista B", "VDTD 02", 4, "07:00", "15:00"),
              ("Motorista C", "VDTD 03", 4, "08:00", "16:00"), ("Motorista D", "VDTD 04", 4, "08:00", "16:00"),
              ("Motorista E", "VDTD 05", 4, "12:00", "20:00")]
    escrever("turnos_2026-12-04.csv", [{"Data": DIA, "Motorista": m, "Viatura": v, "Capacidade": c,
                                         "Início": a, "Fim": b} for m, v, c, a, b in turnos])
    print("ficheiros de exemplo gerados em", PASTA)


if __name__ == "__main__":
    gerar()
