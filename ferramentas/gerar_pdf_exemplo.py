"""Gera dados_exemplo/listagem_transportados_2026-12-04.pdf — uma "Listagem de Transportados" FICTÍCIA
com o mesmo formato do PDF que o software da Decimal exporta (tabela com 16 colunas, A4 deitado).

Serve para os testes e para a demonstração: nenhum dado é real (RGPD).

    python ferramentas/gerar_pdf_exemplo.py
"""
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

DESTINO = Path(__file__).resolve().parent.parent / "dados_exemplo" / "listagem_transportados_2026-12-04.pdf"
DIA = "04-12-2026"
CABECALHO = ["Proc.", "Serviço", "Viatura", "D.H. Ida", "H.\nConsulta", "Utente", "Nº Telem.", "Morada", "Embarque",
             "Origem", "Posição", "Destino", "Retorno", "Acomp.", "D.H.\nRetorno", "Motorista"]

# (proc, serviço, saída, consulta, morada, freguesia, posição, instituição, ida?, retorno, dh_retorno, acomp)
LINHAS = [
    (9001, "SGTD", "08:00", "08:30", "Rua do Calvário 54, 4400-101 Serzedo", "Serzedo", "Sentado",
     "Clínica de Hemodiálise Gaia Sul", True, "Sim", f"{DIA} 11:30", "Não"),
    (9002, "SGTD", "08:00", "08:30", "Rua da Póvoa 97, 4400-102 Madalena", "Madalena", "Tem Cadeira de Rodas",
     "Clínica de Hemodiálise Gaia Sul", True, "Sim", f"{DIA} 11:30", "Não"),
    (9003, "SGTD", "08:00", "09:00", "Rua das Flores 37, 4400-104 Gulpilhares", "Gulpilhares", "Sentado",
     "CHVNG Unidade I (Gaia I)", True, "Sim", "05-12-2026 00:00", "Não"),
    (9004, "SGTD", "08:30", "09:30", "Rua do Outeiro 95, 4400-105 Vilar do Paraíso", "Vilar do Paraíso", "Sentado",
     "Hosp. S. João", True, "Não", "", "Sim"),
    (9004, "SGTD", "12:00", "09:30", "Rua do Outeiro 95, 4400-105 Vilar do Paraíso", "Vilar do Paraíso", "Sentado",
     "Hosp. S. João", False, "Sim", f"{DIA} 12:00", "Sim"),
    (9005, "SGTD", "09:00", "10:00", "Avenida da Igreja 229, 4400-106 Canelas", "Canelas", "Sentado",
     "IPO Porto", True, "Sim", f"{DIA} 13:00", "Sim"),
    (9006, "SGTD", "13:00", "14:00", "Rua do Moinho 109, 4400-107 Vilar do Paraíso", "Vilar do Paraíso", "Sentado",
     "Hospital da Prelada", True, "Sim", f"{DIA} 16:00", "Não"),
    (9007, "Particular", "10:00", "10:30", "Rua das Flores 120, 4400-119 Valadares", "Valadares", "Sentado",
     "CHVNG Unidade I (Gaia I)", True, "Não", "", "Não"),
    (9007, "Particular", "15:00", "10:30", "Rua das Flores 120, 4400-119 Valadares", "Valadares", "Sentado",
     "CHVNG Unidade I (Gaia I)", False, "Sim", f"{DIA} 15:00", "Não"),
    (9008, "SGTD", "11:30", "12:00", "Rua do Outeiro 201, 4400-122 Valadares", "Valadares", "Levar Cadeira de Rodas",
     "Clínica de Hemodiálise Gaia Sul", True, "Sim", f"{DIA} 16:30", "Não"),
    (9009, "SGTD", "10:15", "11:00", "Rua do Souto 103, 4400-114 Gulpilhares", "Gulpilhares", "Sentado",
     "CHVNG Unidade I (Gaia I)", True, "Sim", f"{DIA} 14:00", "Não"),
    (9010, "SGTD", "12:15", "13:00", "Travessa da Fonte 168, 4400-117 Arcozelo", "Arcozelo", "Sentado",
     "Hosp. S. João", True, "Não", "", "Não"),
]


def main():
    estilo = ParagraphStyle("c", fontName="Helvetica", fontSize=6.5, leading=7.5)
    cab = ParagraphStyle("h", parent=estilo, fontName="Helvetica-Bold")
    titulo = ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=9)
    direita = ParagraphStyle("d", fontName="Helvetica", fontSize=8, alignment=2)

    def p(texto, s=estilo):
        return Paragraph(str(texto).replace("\n", "<br/>"), s)

    dados = [[p(c, cab) for c in CABECALHO]]
    for i, (proc, serv, saida, consulta, morada, freg, pos, inst, ida, ret, dh_ret, acomp) in enumerate(LINHAS, start=1):
        origem, destino = (freg, inst) if ida else (inst, freg)
        dados.append([p(x) for x in (
            proc, serv, "", f"{DIA}\n{saida}", consulta, f"Utente Fictício PDF {i:02d}", f"9000000{i:02d}",
            morada + ", Vila Nova de Gaia", morada, origem, pos, destino, ret, acomp, dh_ret, "")])

    larguras = [30, 34, 34, 46, 34, 60, 40, 68, 68, 52, 46, 56, 30, 30, 46, 48]
    tabela = Table(dados, colWidths=larguras, repeatRows=1)
    tabela.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DDDDDD")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    doc = SimpleDocTemplate(str(DESTINO), pagesize=landscape(A4), leftMargin=20, rightMargin=20, topMargin=25, bottomMargin=25,
                            title="Listagem de Transportados (FICTÍCIA)")
    doc.build([
        p("Corporação de Bombeiros Fictícia — DADOS FICTÍCIOS PARA TESTES", titulo),
        p("Listagem de Transportados", direita),
        p(f"Data dos Transportes: {DIA}", direita),
        Spacer(1, 10), tabela,
    ])
    print(f"{len(LINHAS)} linhas -> {DESTINO}")


if __name__ == "__main__":
    main()
