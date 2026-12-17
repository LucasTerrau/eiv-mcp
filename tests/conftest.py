"""Uma API de mentira, com o mesmo formato de resposta do controle-eiv."""

import json

import httpx
import pytest

from eiv_mcp.api import ApiEiv


def processo(id_processo: int, protocolo: str, **campos) -> dict:
    return {
        "id": id_processo,
        "numeroProtocolo": protocolo,
        "empreendimento": "Posto Rota Sul",
        "requerente": "Rota Sul Ltda.",
        "endereco": "Rodovia Estadual, km 12",
        "engenheiroResponsavel": "Eng. Carla Mendes",
        "dataProtocolo": "2026-11-11",
        "prazoAnaliseDias": 30,
        "diasSuspensos": 0,
        "dataVencimento": "2026-12-11",
        "diasRestantes": -6,
        "status": "EM_ANALISE",
        "situacaoPrazo": "VENCIDO",
        "dataConclusao": None,
        "observacoes": None,
        **campos,
    }


class ApiFalsa:
    """Guarda os pedidos recebidos, para os testes conferirem o que foi enviado."""

    def __init__(self) -> None:
        self.pedidos: list[httpx.Request] = []
        self.processos = [
            processo(3, "EIV-2026-0090"),
            processo(2, "EIV-2026-0098", situacaoPrazo="VENCE_EM_BREVE", diasRestantes=5),
            processo(
                5,
                "EIV-2026-0071",
                status="APROVADO",
                situacaoPrazo="CONCLUIDO",
                diasRestantes=None,
                dataConclusao="2026-11-14",
            ),
        ]

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        self.pedidos.append(pedido)
        caminho = pedido.url.path

        if caminho == "/api/processos/resumo":
            return httpx.Response(
                200,
                json={
                    "noPrazo": 0,
                    "venceEmBreve": 1,
                    "vencidos": 1,
                    "suspensos": 0,
                    "concluidos": 1,
                    "total": 3,
                },
            )
        if caminho == "/api/processos/alertas":
            return httpx.Response(
                200, json=[p for p in self.processos if p["status"] == "EM_ANALISE"]
            )
        if caminho == "/api/processos":
            filtros = {
                "status": pedido.url.params.get("status"),
                "situacaoPrazo": pedido.url.params.get("situacao"),
            }
            return httpx.Response(
                200,
                json=[
                    p
                    for p in self.processos
                    if all(valor is None or p[campo] == valor for campo, valor in filtros.items())
                ],
            )
        if pedido.method == "PATCH":
            id_processo = int(caminho.split("/")[3])
            alvo = next(p for p in self.processos if p["id"] == id_processo)
            if alvo["status"] == "APROVADO":
                return httpx.Response(
                    422,
                    json={"detail": "O processo EIV-2026-0071 já foi concluído como APROVADO."},
                )
            return httpx.Response(200, json={**alvo, **json.loads(pedido.content)})
        return httpx.Response(404, json={"detail": "Rota não encontrada."})


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def api_falsa() -> ApiFalsa:
    return ApiFalsa()


@pytest.fixture
def api(api_falsa: ApiFalsa) -> ApiEiv:
    return ApiEiv("http://api.teste", transporte=httpx.MockTransport(api_falsa.responder))
