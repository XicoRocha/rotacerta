"""Converte o resultado do pytest (JUnit XML) na tabela de registo de testes de um sprint.

python -m pytest --junitxml=docs/sprint3/resultados-testes.xml
python ferramentas/registo_testes.py docs/sprint3/resultados-testes.xml

Escreve registo_testes.md na mesma pasta com: ID, User Story, teste, tempo e resultado (Passou/Falhou).
O número do sprint vem do nome da pasta (docs/sprintN).
"""
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path


def main(caminho_xml):
    raiz = ET.parse(caminho_xml).getroot()
    casos = raiz.iter("testcase")
    linhas, passou, falhou = [], 0, 0
    for i, c in enumerate(casos, start=1):
        nome = c.get("name")
        m = re.match(r"test_((?:US|INT|NF)\d+)", nome)
        us = m.group(1) if m else ("Implantação" if "implantacao" in (c.get("classname") or "") else "-")
        falha = c.find("failure") is not None or c.find("error") is not None
        passou += not falha
        falhou += falha
        linhas.append(f"| T{i:02d} | {us} | `{nome}` | {float(c.get('time', 0)):.2f} s | {'Falhou' if falha else 'Passou'} |")
    saida = Path(caminho_xml).with_name("registo_testes.md")
    sprint = re.search(r"sprint(\d+)", str(Path(caminho_xml).resolve().parent))
    saida.write_text(
        f"# Registo de testes — RotaCerta (Sprint {sprint.group(1) if sprint else '?'})\n\nExecutado em {datetime.now():%d/%m/%Y %H:%M} · "
        f"{passou} passaram · {falhou} falharam\n\n| ID | US | Teste | Tempo | Resultado |\n|---|---|---|---|---|\n"
        + "\n".join(linhas) + "\n", encoding="utf-8")
    print(f"{passou} passaram, {falhou} falharam -> {saida}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "docs/sprint3/resultados-testes.xml")
