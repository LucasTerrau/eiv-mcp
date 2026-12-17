"""Formato dos dados que vêm da API e voltam para o assistente."""

from datetime import date
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


class StatusProcesso(StrEnum):
    EM_ANALISE = "EM_ANALISE"
    AGUARDANDO_DOCUMENTOS = "AGUARDANDO_DOCUMENTOS"
    APROVADO = "APROVADO"
    REPROVADO = "REPROVADO"


class SituacaoPrazo(StrEnum):
    NO_PRAZO = "NO_PRAZO"
    VENCE_EM_BREVE = "VENCE_EM_BREVE"
    VENCIDO = "VENCIDO"
    SUSPENSO = "SUSPENSO"
    CONCLUIDO = "CONCLUIDO"


class ModeloDaApi(BaseModel):
    """No Python os campos são snake_case. No JSON, camelCase, igual à API em Java.

    O nome precisa ser o mesmo na entrada e na saída: o SDK gera o esquema das ferramentas a
    partir destes modelos, e o cliente MCP recusa a resposta que não bate com o esquema.
    """

    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True)


class Processo(ModeloDaApi):
    id: int
    numero_protocolo: str
    empreendimento: str
    requerente: str
    endereco: str
    engenheiro_responsavel: str | None = None
    data_protocolo: date
    prazo_analise_dias: int
    dias_suspensos: int
    data_vencimento: date
    dias_restantes: int | None = Field(
        default=None,
        description="Dias até o vencimento. Negativo se já venceu, vazio se o prazo não corre.",
    )
    status: StatusProcesso
    situacao_prazo: SituacaoPrazo
    data_conclusao: date | None = None
    observacoes: str | None = None


class ResumoPrazos(ModeloDaApi):
    no_prazo: int
    vence_em_breve: int
    vencidos: int
    suspensos: int
    concluidos: int
    total: int


class PaginaProcessos(ModeloDaApi):
    total: int = Field(
        description="Quantos processos batem com o filtro, contando todas as páginas."
    )
    processos: list[Processo]
    proximo_inicio: int | None = Field(
        default=None, description="Valor de 'inicio' para pedir a próxima página. Vazio na última."
    )
