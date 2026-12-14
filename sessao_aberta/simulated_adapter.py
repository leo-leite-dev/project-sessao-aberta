"""Adaptador substituto local para projetar o limite da futura integração oficial.

Este módulo não faz HTTP e não contém credenciais. Quando existir cliente oficial,
ele deverá ficar no servidor e obedecer aos mesmos limites documentados.
"""

from dataclasses import dataclass
from enum import StrEnum


class Scenario(StrEnum):
    NORMAL = "normal"
    QUOTA_EXHAUSTED = "quota_exhausted"
    TIMEOUT = "timeout"
    INVALID_RESPONSE = "invalid_response"


class AdapterError(RuntimeError):
    pass


class QuotaExhausted(AdapterError):
    pass


class AdapterTimeout(AdapterError):
    pass


class InvalidResponse(AdapterError):
    pass


@dataclass(frozen=True)
class SimulatedCandidate:
    video_id: str
    source_channel: str
    public: bool = True
    removed: bool = False


@dataclass(frozen=True)
class CandidatePage:
    items: tuple[SimulatedCandidate, ...]
    next_page_token: str | None


class SimulatedCandidateAdapter:
    """Fonte local determinística; a lista de entrada é fixture, não dado coletado."""

    def __init__(
        self,
        fixture: list[SimulatedCandidate],
        scenario: Scenario = Scenario.NORMAL,
        max_pages: int = 3,
        max_page_size: int = 25,
    ) -> None:
        if max_pages < 1 or max_page_size < 1:
            raise ValueError("Os limites devem ser positivos.")
        self._fixture = tuple(fixture)
        self._scenario = scenario
        self._max_pages = max_pages
        self._max_page_size = max_page_size

    def list_candidates(
        self,
        *,
        page: int = 1,
        page_size: int = 10,
    ) -> CandidatePage:
        """Simula descoberta limitada; não valida elegibilidade nem publica."""
        if page < 1 or page > self._max_pages:
            raise ValueError("Página fora do limite configurado.")
        if page_size < 1 or page_size > self._max_page_size:
            raise ValueError("Tamanho de página fora do limite configurado.")

        if self._scenario is Scenario.QUOTA_EXHAUSTED:
            raise QuotaExhausted("Cota simulada esgotada.")
        if self._scenario is Scenario.TIMEOUT:
            raise AdapterTimeout("Timeout simulado.")
        if self._scenario is Scenario.INVALID_RESPONSE:
            raise InvalidResponse("Resposta simulada inválida.")

        # Deduplica por ID, preserva a primeira ocorrência e exclui remoções.
        unique: dict[str, SimulatedCandidate] = {}
        for item in self._fixture:
            if item.public and not item.removed:
                unique.setdefault(item.video_id, item)

        start = (page - 1) * page_size
        items = tuple(list(unique.values())[start : start + page_size])
        has_more = start + page_size < len(unique)
        next_token = str(page + 1) if has_more and page < self._max_pages else None
        return CandidatePage(items=items, next_page_token=next_token)
