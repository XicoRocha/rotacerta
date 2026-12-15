import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("ROTACERTA_BD", ":memory:")   # os testes nunca tocam na base de dados real
RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from fastapi.testclient import TestClient  # noqa: E402

from backend.app.main import criar_app  # noqa: E402

EXEMPLOS = RAIZ / "dados_exemplo"


@pytest.fixture
def cliente():
    """Aplicação nova, com base de dados em memória, para cada teste."""
    return TestClient(criar_app(":memory:"))


@pytest.fixture(scope="module")
def dia_distribuido():
    """Fluxo completo do dia de exemplo, partilhado pelos testes que só leem o resultado."""
    c = TestClient(criar_app(":memory:"))
    c.post("/api/listagens/exemplo?fonte=rotacerta")
    c.post("/api/turnos/exemplo")
    for p in c.get("/api/listagens/1/pontos").json():
        c.patch(f"/api/pontos/{p['id']}", json={"lat": 41.10, "lon": -8.60})
    resultado = c.post("/api/listagens/1/distribuir", json={}).json()
    return c, resultado
