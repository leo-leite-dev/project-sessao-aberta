"""Transporte HTTP servidor-only para a consulta manual do piloto privado.

Não é instanciado nem acionado pela aplicação pública. O padrão é desligado;
testes injetam um opener fictício e nunca abrem sockets.
"""

import json
from collections.abc import Callable, Mapping
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import (
    HTTPRedirectHandler,
    Request,
    build_opener,
)


YOUTUBE_VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"
PILOT_VIDEO_IDS = (
    "UPerb922QGM",
    "soRIjIJAUfA",
    "eRsGyueVLvQ",
    "WhWc3b3KhnY",
    "MF1qEhBSfq4",
)
PILOT_PARTS = "snippet,status,contentDetails"
DEFAULT_TIMEOUT_SECONDS = 10.0
DEFAULT_QUOTA_BUDGET_UNITS = 1
VIDEOS_LIST_QUOTA_UNITS = 1


class NoRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _open_without_redirects(request: Request, *, timeout: float):
    # Não encaminhar x-goog-api-key para um host de redirecionamento.
    return build_opener(NoRedirectHandler).open(request, timeout=timeout)


class HttpTransportError(RuntimeError):
    pass


class TransportDisabled(HttpTransportError):
    pass


class PilotCommandRequired(HttpTransportError):
    pass


class MissingApiKey(HttpTransportError):
    pass


class UnapprovedVideoIds(HttpTransportError):
    pass


class PilotRequestAlreadyUsed(HttpTransportError):
    pass


class InvalidHttpResponse(HttpTransportError):
    pass


class HttpRequestFailed(HttpTransportError):
    pass


class ApiBudgetExceeded(HttpTransportError):
    pass


class YouTubeDataHttpTransport:
    """Uma única consulta videos.list por instância; sem retries ou outros endpoints."""

    def __init__(
        self,
        *,
        enabled: bool = False,
        explicit_private_pilot_command: bool = False,
        api_key: str | None = None,
        opener: Callable[..., Any] | None = None,
        allowed_video_ids: tuple[str, ...] = PILOT_VIDEO_IDS,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
        quota_budget_units: int = DEFAULT_QUOTA_BUDGET_UNITS,
    ) -> None:
        if not allowed_video_ids or len(allowed_video_ids) > 50:
            raise ValueError("A allowlist deve conter de 1 a 50 IDs.")
        if len(set(allowed_video_ids)) != len(allowed_video_ids):
            raise ValueError("A allowlist contém IDs duplicados.")
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds deve ser positivo.")
        if quota_budget_units < 1:
            raise ValueError("quota_budget_units deve ser positivo.")
        if type(enabled) is not bool or type(explicit_private_pilot_command) is not bool:
            raise ValueError("Os controles de ativação devem ser booleanos.")
        if enabled and explicit_private_pilot_command is not True:
            raise PilotCommandRequired(
                "Ativar o transporte requer comando explícito do piloto privado."
            )
        self._enabled = enabled
        self._api_key = api_key
        self._opener = opener or _open_without_redirects
        self._allowed_video_ids = allowed_video_ids
        self._timeout_seconds = timeout_seconds
        self._quota_budget_units = quota_budget_units
        self._quota_units_used = 0
        self._request_started = False

    def get(self, path: str, params: dict[str, str]) -> Mapping[str, Any]:
        if not self._enabled:
            raise TransportDisabled("Transporte do piloto privado está desligado.")
        if not self._api_key:
            raise MissingApiKey("Credencial não foi injetada no processo.")
        if self._quota_units_used + VIDEOS_LIST_QUOTA_UNITS > self._quota_budget_units:
            raise ApiBudgetExceeded("Orçamento configurado insuficiente; nenhuma chamada feita.")
        if self._request_started:
            raise PilotRequestAlreadyUsed("Uma execução permite apenas uma chamada.")
        self._validate_request(path, params)

        # Marcar antes do I/O impede retentativa mesmo em timeout/erro.
        self._request_started = True
        self._quota_units_used += VIDEOS_LIST_QUOTA_UNITS
        url = f"{YOUTUBE_VIDEOS_URL}?{urlencode(params)}"
        request = Request(
            url,
            headers={
                "Accept": "application/json",
                "x-goog-api-key": self._api_key,
            },
            method="GET",
        )
        try:
            with self._opener(request, timeout=self._timeout_seconds) as response:
                body = response.read()
        except HTTPError as error:
            body = error.read()
            parsed = self._parse_json(body)
            if "error" in parsed:
                return parsed
            raise HttpRequestFailed(f"HTTP {error.code} sem erro estruturado da API.") from None
        except URLError as error:
            if isinstance(error.reason, TimeoutError):
                raise TimeoutError("Timeout do transporte YouTube.") from None
            raise HttpRequestFailed("Falha no transporte YouTube.") from None
        except TimeoutError:
            raise TimeoutError("Timeout do transporte YouTube.") from None
        except OSError:
            raise HttpRequestFailed("Falha no transporte YouTube.") from None
        except Exception:
            # Não propagar exceções de opener que possam carregar o Request/header.
            raise HttpRequestFailed("Falha no transporte YouTube.") from None
        return self._parse_json(body)

    def _validate_request(self, path: str, params: dict[str, str]) -> None:
        if path != "videos.list":
            raise UnapprovedVideoIds("Piloto privado aceita somente videos.list.")
        if set(params) != {"part", "id"} or params.get("part") != PILOT_PARTS:
            raise UnapprovedVideoIds("Parâmetros fora do contrato do piloto.")
        requested_ids = tuple(params.get("id", "").split(","))
        if (
            requested_ids != self._allowed_video_ids
            or len(set(requested_ids)) != len(requested_ids)
        ):
            raise UnapprovedVideoIds("IDs não correspondem à allowlist exata do piloto.")

    @staticmethod
    def _parse_json(body: bytes) -> Mapping[str, Any]:
        try:
            parsed = json.loads(body)
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise InvalidHttpResponse("Resposta HTTP não contém JSON válido.") from None
        if not isinstance(parsed, Mapping):
            raise InvalidHttpResponse("Resposta HTTP JSON não é um objeto.")
        return parsed
