"""Testa as ferramentas do jeito que um assistente usa: por um cliente MCP."""

import httpx
import pytest
from mcp import Client

from eiv_mcp.api import ApiEiv
from eiv_mcp.servidor import criar_servidor

pytestmark = pytest.mark.anyio


def texto(resultado) -> str:
    return " ".join(bloco.text for bloco in resultado.content)


async def test_sem_escrita_so_aparecem_ferramentas_de_leitura(api):
    async with Client(criar_servidor(api)) as cliente:
        ferramentas = (await cliente.list_tools()).tools

    assert {f.name for f in ferramentas} == {
        "eiv_resumo_prazos",
        "eiv_listar_alertas",
        "eiv_listar_processos",
        "eiv_buscar_processo",
    }
    assert all(f.annotations.read_only_hint for f in ferramentas)


async def test_com_escrita_a_mudanca_de_status_vem_marcada_como_destrutiva(api):
    async with Client(criar_servidor(api, permitir_escrita=True)) as cliente:
        ferramentas = {f.name: f for f in (await cliente.list_tools()).tools}

    assert ferramentas["eiv_alterar_status"].annotations.destructive_hint is True


async def test_resumo(api):
    async with Client(criar_servidor(api)) as cliente:
        resultado = await cliente.call_tool("eiv_resumo_prazos", {})

    assert resultado.structured_content["vencidos"] == 1
    assert resultado.structured_content["total"] == 3


async def test_alertas_trazem_so_processos_em_analise(api):
    async with Client(criar_servidor(api)) as cliente:
        resultado = await cliente.call_tool("eiv_listar_alertas", {})

    processos = resultado.structured_content["result"]
    assert [p["numeroProtocolo"] for p in processos] == ["EIV-2026-0090", "EIV-2026-0098"]


async def test_filtros_chegam_na_api(api, api_falsa):
    async with Client(criar_servidor(api)) as cliente:
        resultado = await cliente.call_tool(
            "eiv_listar_processos", {"status": "EM_ANALISE", "situacao": "VENCIDO"}
        )

    assert dict(api_falsa.pedidos[-1].url.params) == {
        "status": "EM_ANALISE",
        "situacao": "VENCIDO",
    }
    assert resultado.structured_content["total"] == 1


async def test_paginacao(api):
    async with Client(criar_servidor(api)) as cliente:
        primeira = await cliente.call_tool("eiv_listar_processos", {"limite": 2})
        segunda = await cliente.call_tool("eiv_listar_processos", {"limite": 2, "inicio": 2})

    assert len(primeira.structured_content["processos"]) == 2
    assert primeira.structured_content["proximoInicio"] == 2
    assert len(segunda.structured_content["processos"]) == 1
    assert segunda.structured_content["proximoInicio"] is None


async def test_busca_ignora_maiusculas_e_espacos(api):
    async with Client(criar_servidor(api)) as cliente:
        resultado = await cliente.call_tool("eiv_buscar_processo", {"protocolo": " eiv-2026-0090 "})

    assert resultado.structured_content["id"] == 3


async def test_protocolo_inexistente_explica_o_que_fazer(api):
    async with Client(criar_servidor(api)) as cliente:
        resultado = await cliente.call_tool("eiv_buscar_processo", {"protocolo": "EIV-1999-0001"})

    assert resultado.is_error
    assert "EIV-1999-0001" in texto(resultado)
    assert "eiv_listar_processos" in texto(resultado)


async def test_status_invalido_nem_chega_na_api(api, api_falsa):
    async with Client(criar_servidor(api)) as cliente:
        resultado = await cliente.call_tool("eiv_listar_processos", {"status": "CANCELADO"})

    assert resultado.is_error
    assert api_falsa.pedidos == []


async def test_altera_status_pelo_protocolo(api, api_falsa):
    async with Client(criar_servidor(api, permitir_escrita=True)) as cliente:
        resultado = await cliente.call_tool(
            "eiv_alterar_status", {"protocolo": "EIV-2026-0090", "novo_status": "APROVADO"}
        )

    assert resultado.structured_content["status"] == "APROVADO"
    assert api_falsa.pedidos[-1].url.path == "/api/processos/3/status"


async def test_regra_de_negocio_da_api_chega_ao_assistente(api):
    async with Client(criar_servidor(api, permitir_escrita=True)) as cliente:
        resultado = await cliente.call_tool(
            "eiv_alterar_status", {"protocolo": "EIV-2026-0071", "novo_status": "EM_ANALISE"}
        )

    assert resultado.is_error
    assert "já foi concluído" in texto(resultado)


@pytest.mark.parametrize(
    ("falha", "trecho"),
    [
        (httpx.ConnectError("recusada"), "controle-eiv está rodando"),
        (httpx.ReadTimeout("demorou"), "demorou mais de 10 segundos"),
    ],
)
async def test_falha_de_rede_vira_mensagem_util(falha, trecho):
    def falhar(_: httpx.Request) -> httpx.Response:
        raise falha

    api = ApiEiv("http://api.teste", transporte=httpx.MockTransport(falhar))
    async with Client(criar_servidor(api)) as cliente:
        resultado = await cliente.call_tool("eiv_resumo_prazos", {})

    assert resultado.is_error
    assert trecho in texto(resultado)


async def test_erro_sem_corpo_json_nao_quebra():
    transporte = httpx.MockTransport(lambda _: httpx.Response(502, text="Bad Gateway"))
    async with Client(criar_servidor(ApiEiv("http://api.teste", transporte))) as cliente:
        resultado = await cliente.call_tool("eiv_resumo_prazos", {})

    assert resultado.is_error
    assert "erro 502" in texto(resultado)
