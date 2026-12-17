"""Ponto de entrada: lê a configuração do ambiente e sobe o servidor por stdio."""

import logging
import os
import sys

from eiv_mcp.api import ApiEiv
from eiv_mcp.servidor import criar_servidor

URL_PADRAO = "http://localhost:8080"


def main() -> None:
    # No stdio, a saída padrão é do protocolo. Os logs precisam ir para a saída de erro.
    sys.stderr.reconfigure(encoding="utf-8")  # No Windows o padrão quebra os acentos.
    logging.basicConfig(
        stream=sys.stderr,
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)

    api = ApiEiv(os.environ.get("EIV_API_URL", URL_PADRAO))
    permitir_escrita = os.environ.get("EIV_PERMITIR_ESCRITA", "").strip().lower() == "true"
    criar_servidor(api, permitir_escrita).run()


if __name__ == "__main__":
    main()
