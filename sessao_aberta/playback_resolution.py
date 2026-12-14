"""Decisão local de apresentação; não cria player nem consulta o YouTube."""

from dataclasses import dataclass
from enum import StrEnum
from urllib.parse import urlencode

from sessao_aberta.catalog import (
    Candidate,
    PlaybackStatus,
    PriceStatus,
    is_catalog_eligible,
)


class PlaybackAction(StrEnum):
    NOT_LISTED = "not_listed"
    EMBED_OFFICIAL = "embed_official"
    OPEN_OFFICIAL = "open_official"


@dataclass(frozen=True)
class PlaybackResolution:
    catalog_visible: bool
    action: PlaybackAction
    message: str
    official_url: str | None
    player_video_id: str | None
    requires_user_action: bool


def resolve_playback(candidate: Candidate) -> PlaybackResolution:
    """Mantém elegibilidade editorial independente do estado técnico de reprodução."""
    if not is_catalog_eligible(candidate):
        return PlaybackResolution(
            catalog_visible=False,
            action=PlaybackAction.NOT_LISTED,
            message="Fora do catálogo: item privado, removido ou não aprovado editorialmente.",
            official_url=None,
            player_video_id=None,
            requires_user_action=False,
        )

    official_url = (
        "https://www.youtube.com/watch?"
        + urlencode({"v": candidate.id})
    )
    status = candidate.playback.status
    price = candidate.playback.price

    if status is PlaybackStatus.AVAILABLE and price is not PriceStatus.PAYMENT_REQUIRED:
        return PlaybackResolution(
            catalog_visible=True,
            action=PlaybackAction.EMBED_OFFICIAL,
            message=(
                "Abrir o player oficial após ação do usuário; "
                "acesso e preço são decididos pelo YouTube."
            ),
            official_url=official_url,
            player_video_id=candidate.id,
            requires_user_action=True,
        )

    if status is PlaybackStatus.REGION_BLOCKED:
        message = "O player informou restrição regional; abrir no YouTube, sem garantia de reprodução."
    elif status is PlaybackStatus.EMBEDDING_BLOCKED:
        message = "A incorporação não está permitida; abrir no YouTube, sem contornar a restrição."
    elif (
        status is PlaybackStatus.PAYMENT_REQUIRED
        or price is PriceStatus.PAYMENT_REQUIRED
    ):
        message = "A reprodução pode exigir pagamento; abrir no YouTube, sem promessa de gratuidade."
    else:
        message = "Estado de reprodução não confirmado; verificar no YouTube."

    return PlaybackResolution(
        catalog_visible=True,
        action=PlaybackAction.OPEN_OFFICIAL,
        message=message,
        official_url=official_url,
        player_video_id=None,
        requires_user_action=True,
    )
