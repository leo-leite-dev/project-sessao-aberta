"""CLI local do piloto privado; não há rota web nem execução automática."""

import argparse
from contextlib import redirect_stderr
import json
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TextIO

from sessao_aberta.youtube_http_transport import (
    PILOT_PARTS,
    PILOT_VIDEO_IDS,
    HttpTransportError,
    YouTubeDataHttpTransport,
)
from sessao_aberta.private_preview import render_private_preview
from sessao_aberta.private_demo import render_private_demo


API_KEY_ENV = "SESSAO_ABERTA_YOUTUBE_API_KEY"
API_QUOTA_ENV = "SESSAO_ABERTA_YOUTUBE_MAX_UNITS"
DEFAULT_LIVE_QUOTA_UNITS = 1
PREVIEW_FIXTURE = (
    Path(__file__).parents[1] / "fixtures" / "private-pilot-preview.json"
)
PREVIEW_HTML_PATH = Path(__file__).parents[1] / "private-pilot-preview.html"
QA_BENCH_HTML_PATH = Path(__file__).parents[1] / "private-pilot-qa-bench.html"


class _SafeArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        if message.startswith("unrecognized arguments:"):
            message = "opcoes nao suportadas; credenciais so podem vir do ambiente do processo"
        super().error(message)


def main(
    argv: Sequence[str] | None = None,
    *,
    environ: Mapping[str, str] | None = None,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
    opener_factory=None,
) -> int:
    out = stdout if stdout is not None else sys.stdout
    err = stderr if stderr is not None else sys.stderr
    parser = _SafeArgumentParser(
        prog="sessao-aberta-private-pilot",
        description="Consulta privada manual; por padrao executa somente preview local.",
    )
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--live",
        action="store_true",
        help="autoriza uma única chamada real videos.list para os IDs allowlisted",
    )
    modes.add_argument(
        "--view",
        action="store_true",
        help="gera a visao HTML local do preview, sem rede",
    )
    modes.add_argument(
        "--refresh-view",
        action="store_true",
        help="atualiza explicitamente o HTML local do preview, sem rede",
    )
    modes.add_argument(
        "--qa-bench",
        action="store_true",
        help="gera página descartável de QA, com destinos registrados localmente",
    )
    modes.add_argument(
        "--refresh-qa-bench",
        action="store_true",
        help="atualiza explicitamente a página local descartável de QA",
    )
    with redirect_stderr(err):
        args = parser.parse_args(argv)

    if args.view or args.refresh_view:
        if args.view and PREVIEW_HTML_PATH.exists():
            print(
                f"Preview ja existe e nao sera sobrescrito: {PREVIEW_HTML_PATH}",
                file=err,
            )
            return 1
        try:
            preview_html = render_private_demo()
            PREVIEW_HTML_PATH.write_text(preview_html, encoding="utf-8")
        except (OSError, ValueError, KeyError):
            print("Nao foi possivel gerar o preview local; sem rede.", file=err)
            return 1
        message = (
            "Preview HTML local atualizado"
            if args.refresh_view
            else "Preview HTML local criado"
        )
        print(f"{message}: {PREVIEW_HTML_PATH}", file=out)
        return 0

    if args.qa_bench or args.refresh_qa_bench:
        if args.qa_bench and QA_BENCH_HTML_PATH.exists():
            print(
                f"Bancada QA ja existe e nao sera sobrescrita: {QA_BENCH_HTML_PATH}",
                file=err,
            )
            return 1
        try:
            bench_html = render_private_preview(qa_bench=True)
            QA_BENCH_HTML_PATH.write_text(bench_html, encoding="utf-8")
        except (OSError, ValueError, KeyError):
            print("Nao foi possivel gerar a bancada QA local; sem rede.", file=err)
            return 1
        message = (
            "Bancada QA local atualizada"
            if args.refresh_qa_bench
            else "Bancada QA local criada"
        )
        print(f"{message}: {QA_BENCH_HTML_PATH}", file=out)
        return 0

    if not args.live:
        try:
            preview = json.loads(PREVIEW_FIXTURE.read_text(encoding="utf-8"))
            if not isinstance(preview, Mapping):
                raise ValueError
            items = preview["items"]
            if not isinstance(items, list):
                raise ValueError
        except (OSError, ValueError, KeyError, json.JSONDecodeError):
            print("Preview local indisponivel; nenhuma rede foi consultada.", file=err)
            return 1
        print(
            f"PREVIEW local: {len(items)} registros ficticios; sem rede.",
            file=out,
        )
        return 0

    process_environment = os.environ if environ is None else environ
    api_key = process_environment.get(API_KEY_ENV)
    if not isinstance(api_key, str) or not api_key.strip():
        print(
            f"Execucao recusada: credencial ausente no processo ({API_KEY_ENV}).",
            file=err,
        )
        return 2
    try:
        quota_budget_units = int(
            process_environment.get(
                API_QUOTA_ENV,
                str(DEFAULT_LIVE_QUOTA_UNITS),
            )
        )
        if quota_budget_units < 1:
            raise ValueError
    except (TypeError, ValueError):
        print(
            f"Execucao recusada: limite invalido em {API_QUOTA_ENV}.",
            file=err,
        )
        return 2

    opener = opener_factory() if opener_factory is not None else None
    transport = YouTubeDataHttpTransport(
        enabled=True,
        explicit_private_pilot_command=True,
        api_key=api_key,
        opener=opener,
        quota_budget_units=quota_budget_units,
    )
    try:
        response = transport.get(
            "videos.list",
            {
                "part": PILOT_PARTS,
                "id": ",".join(PILOT_VIDEO_IDS),
            },
        )
    except (HttpTransportError, TimeoutError):
        print("Consulta falhou; detalhes redigidos. Sem retentativa.", file=err)
        return 1
    except Exception:
        # Não expor mensagem/traceback de transporte que possa conter dados sensíveis.
        print("Consulta falhou; detalhes redigidos. Sem retentativa.", file=err)
        return 1

    if "error" in response:
        print("API retornou erro; detalhes redigidos. Sem retentativa.", file=err)
        return 1
    items = response.get("items")
    if not isinstance(items, list):
        print("Resposta invalida; detalhes redigidos. Sem retentativa.", file=err)
        return 1
    print(
        f"Consulta manual concluida: {len(items)} registros recebidos; "
        "revisao editorial nao executada.",
        file=out,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
