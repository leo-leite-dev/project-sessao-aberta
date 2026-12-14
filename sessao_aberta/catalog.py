"""Regras editoriais locais; não consulta serviços externos."""

from dataclasses import dataclass
from enum import StrEnum


EDITORIAL_CATEGORY = "Filme completo"


class Decision(StrEnum):
    APPROVED = "approved"
    REJECTED = "rejected"
    UNCERTAIN = "uncertain"


class UploadKind(StrEnum):
    COMMON_VIDEO = "common_video"
    YOUTUBE_FILMES_STORE = "youtube_filmes_store"


class PlaybackStatus(StrEnum):
    UNKNOWN = "unknown"
    AVAILABLE = "available"
    REGION_BLOCKED = "region_blocked"
    EMBEDDING_BLOCKED = "embedding_blocked"
    PAYMENT_REQUIRED = "payment_required"


class PriceStatus(StrEnum):
    UNKNOWN = "unknown"
    NO_PRICE_INDICATED = "no_price_indicated"
    PAYMENT_REQUIRED = "payment_required"


@dataclass(frozen=True)
class PlaybackInfo:
    """Estado auxiliar para a experiência de reprodução; nunca decide elegibilidade."""

    status: PlaybackStatus = PlaybackStatus.UNKNOWN
    price: PriceStatus = PriceStatus.UNKNOWN


@dataclass(frozen=True)
class Candidate:
    # Identificadores da amostra são fictícios e deliberadamente não são IDs YouTube.
    id: str
    title: str
    decision: Decision
    reason: str
    complete: bool | None
    authorized_source: bool | None
    upload_kind: UploadKind
    public: bool
    removed: bool
    playback: PlaybackInfo = PlaybackInfo()
    duration_minutes: int | None = None  # Sinal de triagem, nunca requisito de aceite.


def is_catalog_eligible(candidate: Candidate) -> bool:
    """Fail closed: somente aprovação humana e todas as evidências positivas publicam."""
    return (
        candidate.decision is Decision.APPROVED
        and candidate.complete is True
        and candidate.authorized_source is True
        and candidate.upload_kind is UploadKind.COMMON_VIDEO
        and candidate.public is True
        and candidate.removed is False
    )


def catalog_items(candidates: list[Candidate]) -> list[Candidate]:
    """Retorna a vitrine fictícia; não promove nem altera decisões editoriais."""
    return [item for item in candidates if is_catalog_eligible(item)]
