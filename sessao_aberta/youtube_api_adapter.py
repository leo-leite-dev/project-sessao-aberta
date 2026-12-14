"""Conector de descoberta por seam de transporte; não implementa HTTP real."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Protocol


class ApiAdapterError(RuntimeError):
    pass


class SourceNotApproved(ApiAdapterError):
    pass


class QuotaExhausted(ApiAdapterError):
    pass


class AdapterTimeout(ApiAdapterError):
    pass


class InvalidResponse(ApiAdapterError):
    pass


class ApiRequestFailed(ApiAdapterError):
    pass


class ApiBudgetExceeded(ApiAdapterError):
    pass


class SourceRefreshAlreadyUsed(ApiAdapterError):
    pass


class SimulatedTransport(Protocol):
    """Interface de transporte injetada; esta prova não possui implementação de rede."""

    def get(self, path: str, params: dict[str, str]) -> Mapping[str, Any]:
        ...


@dataclass(frozen=True)
class ApiQuotaPolicy:
    """Teto por instância/rodada; custos devem ser reconfirmados antes de live."""

    max_units_per_run: int = 350
    search_list_units: int = 100
    videos_list_units: int = 1
    max_pages_per_run: int = 3
    max_page_size: int = 50

    def __post_init__(self) -> None:
        if self.max_units_per_run < 1:
            raise ValueError("max_units_per_run deve ser positivo.")
        if self.search_list_units < 1 or self.videos_list_units < 1:
            raise ValueError("Os custos de endpoint devem ser positivos.")
        if not 1 <= self.max_pages_per_run <= 3:
            raise ValueError("max_pages_per_run deve ficar entre 1 e 3.")
        if not 1 <= self.max_page_size <= 50:
            raise ValueError("max_page_size deve ficar entre 1 e 50.")


@dataclass
class _QuotaMeter:
    policy: ApiQuotaPolicy
    units_used: int = 0

    def charge(self, path: str) -> None:
        costs = {
            "search.list": self.policy.search_list_units,
            "videos.list": self.policy.videos_list_units,
        }
        cost = costs.get(path)
        if cost is None:
            raise InvalidResponse("Endpoint sem custo configurado no orçamento.")
        if self.units_used + cost > self.policy.max_units_per_run:
            raise ApiBudgetExceeded("Orçamento da rodada atingido; sem nova chamada.")
        # Conta tentativas antes do transporte; timeout/erro não libera retry.
        self.units_used += cost


@dataclass(frozen=True)
class OfficialYouTubeAdapter:
    transport: SimulatedTransport
    approved_sources: Mapping[str, str]
    max_pages: int = 3
    page_size: int = 25
    quota_policy: ApiQuotaPolicy = ApiQuotaPolicy()
    _queried_sources: set[str] = field(
        default_factory=set,
        init=False,
        repr=False,
        compare=False,
    )
    _quota_meter: _QuotaMeter = field(
        init=False,
        repr=False,
        compare=False,
    )

    def __post_init__(self) -> None:
        if self.max_pages < 1:
            raise ValueError("max_pages deve ser positivo.")
        if self.max_pages > self.quota_policy.max_pages_per_run:
            raise ValueError("max_pages excede o orçamento operacional.")
        if not 1 <= self.page_size <= self.quota_policy.max_page_size:
            raise ValueError("page_size excede o limite operacional.")
        object.__setattr__(self, "_quota_meter", _QuotaMeter(self.quota_policy))

    def discover_ids(self, source_id: str) -> tuple[str, ...]:
        """Descobre e confere IDs em fonte allowlisted; não aprova conteúdo editorial."""
        channel_id = self.approved_sources.get(source_id)
        if channel_id is None:
            raise SourceNotApproved("Fonte fora da allowlist editorial.")
        if source_id in self._queried_sources:
            raise SourceRefreshAlreadyUsed(
                "Uma fonte só pode ser consultada uma vez por instância."
            )
        self._queried_sources.add(source_id)

        discovered: list[str] = []
        seen: set[str] = set()
        seen_page_tokens: set[str] = set()
        page_token: str | None = None
        for _ in range(self.max_pages):
            params = {
                "part": "snippet",
                "channelId": channel_id,
                "type": "video",
                "maxResults": str(self.page_size),
            }
            if page_token is not None:
                params["pageToken"] = page_token

            response = self._get("search.list", params)
            items = response.get("items")
            if not isinstance(items, list):
                raise InvalidResponse("search.list sem lista items.")
            for item in items:
                video_id = self._search_video_id(item)
                if video_id is not None and video_id not in seen:
                    seen.add(video_id)
                    discovered.append(video_id)

            next_token = response.get("nextPageToken")
            if next_token is None:
                break
            if not isinstance(next_token, str) or not next_token:
                raise InvalidResponse("nextPageToken inválido.")
            if next_token in seen_page_tokens:
                break
            seen_page_tokens.add(next_token)
            page_token = next_token

        return self._verify_public_ids(discovered, channel_id)

    def _verify_public_ids(self, video_ids: list[str], channel_id: str) -> tuple[str, ...]:
        verified: list[str] = []
        batch_size = self.quota_policy.max_page_size
        for offset in range(0, len(video_ids), batch_size):
            batch = video_ids[offset : offset + batch_size]
            response = self._get(
                "videos.list",
                {
                    "part": "snippet,status",
                    "id": ",".join(batch),
                },
            )
            items = response.get("items")
            if not isinstance(items, list):
                raise InvalidResponse("videos.list sem lista items.")
            requested = set(batch)
            returned: set[str] = set()
            for item in items:
                if not isinstance(item, Mapping):
                    raise InvalidResponse("Item inválido em videos.list.")
                video_id = item.get("id")
                snippet = item.get("snippet")
                status = item.get("status")
                if (
                    not isinstance(video_id, str)
                    or not isinstance(snippet, Mapping)
                    or not isinstance(status, Mapping)
                ):
                    raise InvalidResponse("Detalhes do vídeo incompletos.")
                if video_id in requested and video_id not in returned:
                    returned.add(video_id)
                    if (
                        snippet.get("channelId") == channel_id
                        and status.get("privacyStatus") == "public"
                    ):
                        verified.append(video_id)
        return tuple(verified)

    def _get(self, path: str, params: dict[str, str]) -> Mapping[str, Any]:
        self._quota_meter.charge(path)
        try:
            response = self.transport.get(path, params)
        except TimeoutError as error:
            raise AdapterTimeout("Timeout do transporte simulado.") from error
        if not isinstance(response, Mapping):
            raise InvalidResponse("Resposta da API não é um objeto.")
        error_data = response.get("error")
        if error_data is not None:
            self._raise_api_error(error_data)
        return response

    @staticmethod
    def _search_video_id(item: Any) -> str | None:
        if not isinstance(item, Mapping):
            raise InvalidResponse("Item inválido em search.list.")
        id_data = item.get("id")
        if not isinstance(id_data, Mapping):
            raise InvalidResponse("ID inválido em search.list.")
        video_id = id_data.get("videoId")
        if not isinstance(video_id, str) or not video_id:
            raise InvalidResponse("videoId ausente em search.list.")
        return video_id

    @staticmethod
    def _raise_api_error(error_data: Any) -> None:
        if not isinstance(error_data, Mapping):
            raise InvalidResponse("Objeto error inválido.")
        errors = error_data.get("errors", [])
        reason = None
        if isinstance(errors, list) and errors and isinstance(errors[0], Mapping):
            reason = errors[0].get("reason")
        if reason in {"quotaExceeded", "dailyLimitExceeded"}:
            raise QuotaExhausted("Cota simulada esgotada.")
        raise ApiRequestFailed(f"Erro da API simulado: {reason or 'desconhecido'}.")
