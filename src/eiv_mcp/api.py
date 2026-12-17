"""Conversa com a API controle-eiv por HTTP."""

import logging
import time
from typing import Any

import httpx
from pydantic import TypeAdapter

from eiv_mcp.modelos import Processo, ResumoPrazos, SituacaoPrazo, StatusProcesso

logger = logging.getLogger(__name__)

TEMPO_LIMITE_SEGUNDOS = 10.0
_lista_de_processos = TypeAdapter(list[Processo])


class ErroDaApi(Exception):
    """Falha esperada, com uma mensagem que o assistente consegue ler e explicar."""


class ApiEiv:
    def __init__(self, url: str, transporte: httpx.AsyncBaseTransport | None = None) -> None:
        # O transporte só é passado nos testes, para simular a API sem rede.
        self._url = url
        self._http = httpx.AsyncClient(
            base_url=url, timeout=TEMPO_LIMITE_SEGUNDOS, transport=transporte
        )

    async def fechar(self) -> None:
        await self._http.aclose()

    async def resumo(self) -> ResumoPrazos:
        return ResumoPrazos.model_validate(await self._pedir("GET", "/api/processos/resumo"))

    async def alertas(self) -> list[Processo]:
        return _lista_de_processos.validate_python(
            await self._pedir("GET", "/api/processos/alertas")
        )

    async def listar(
        self, status: StatusProcesso | None = None, situacao: SituacaoPrazo | None = None
    ) -> list[Processo]:
        filtros = {"status": status, "situacao": situacao}
        parametros = {nome: valor.value for nome, valor in filtros.items() if valor}
        return _lista_de_processos.validate_python(
            await self._pedir("GET", "/api/processos", params=parametros)
        )

    async def alterar_status(self, id_processo: int, status: StatusProcesso) -> Processo:
        return Processo.model_validate(
            await self._pedir(
                "PATCH", f"/api/processos/{id_processo}/status", json={"status": status.value}
            )
        )

    async def _pedir(self, metodo: str, caminho: str, **opcoes: Any) -> Any:
        inicio = time.perf_counter()
        try:
            resposta = await self._http.request(metodo, caminho, **opcoes)
        except httpx.TimeoutException as erro:
            logger.warning("%s %s passou do tempo limite", metodo, caminho)
            raise ErroDaApi(
                f"A API demorou mais de {TEMPO_LIMITE_SEGUNDOS:.0f} segundos para responder. "
                "Tente de novo em instantes."
            ) from erro
        except httpx.TransportError as erro:
            logger.warning("%s %s falhou: %s", metodo, caminho, type(erro).__name__)
            raise ErroDaApi(
                f"Não consegui falar com a API em {self._url}. "
                "Confira se o controle-eiv está rodando e se EIV_API_URL está certa."
            ) from erro

        duracao_ms = (time.perf_counter() - inicio) * 1000
        logger.info("%s %s -> %d em %.0f ms", metodo, caminho, resposta.status_code, duracao_ms)

        if resposta.is_error:
            raise ErroDaApi(_explicar_erro(resposta))
        return resposta.json()


def _explicar_erro(resposta: httpx.Response) -> str:
    """Aproveita o 'detail' do Problem Details (RFC 9457), que a API já devolve em português."""
    try:
        detalhe = resposta.json().get("detail")
    except (ValueError, AttributeError):
        detalhe = None
    return detalhe or f"A API respondeu com erro {resposta.status_code}."
