"""Sobe o servidor como processo separado e conversa com a API de verdade.

Só roda com EIV_API_URL definida. Usa os 5 processos de exemplo que o controle-eiv cadastra
ao subir com o banco em memória.
"""

import os
import sys

import pytest
from mcp import Client, StdioServerParameters

URL = os.environ.get("EIV_API_URL")

pytestmark = [
    pytest.mark.anyio,
    pytest.mark.integracao,
    pytest.mark.skipif(not URL, reason="EIV_API_URL não definida"),
]


def servidor(permitir_escrita: bool = False) -> StdioServerParameters:
    return StdioServerParameters(
        command=sys.executable,
        args=["-m", "eiv_mcp"],
        env={"EIV_API_URL": URL, "EIV_PERMITIR_ESCRITA": str(permitir_escrita).lower()},
    )


async def test_consulta_os_processos_de_exemplo():
    async with Client(servidor()) as cliente:
        resumo = await cliente.call_tool("eiv_resumo_prazos", {})
        alertas = await cliente.call_tool("eiv_listar_alertas", {})

    assert resumo.structured_content["total"] == 5
    assert alertas.structured_content["result"][0]["numeroProtocolo"] == "EIV-2026-0090"


async def test_processo_concluido_nao_reabre():
    async with Client(servidor(permitir_escrita=True)) as cliente:
        resultado = await cliente.call_tool(
            "eiv_alterar_status", {"protocolo": "EIV-2026-0071", "novo_status": "EM_ANALISE"}
        )
        depois = await cliente.call_tool("eiv_buscar_processo", {"protocolo": "EIV-2026-0071"})

    assert resultado.is_error
    assert depois.structured_content["status"] == "APROVADO"
