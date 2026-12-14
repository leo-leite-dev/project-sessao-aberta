"""Snapshots mínimos da API separados das anotações e decisões editoriais."""

from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone


MAX_API_SNAPSHOT_AGE = timedelta(days=30)


class SnapshotPolicyError(ValueError):
    pass


@dataclass(frozen=True)
class ApiSnapshot:
    """Somente fatos técnicos mínimos, sem guardar o payload bruto da resposta."""

    video_id: str
    source_channel_id: str
    privacy_status: str
    checked_at: datetime
    expires_at: datetime

    def __post_init__(self) -> None:
        if (
            self.checked_at.tzinfo is None
            or self.checked_at.utcoffset() is None
            or self.expires_at.tzinfo is None
            or self.expires_at.utcoffset() is None
        ):
            raise SnapshotPolicyError("As datas do snapshot precisam conter fuso horário.")
        age = self.expires_at.astimezone(timezone.utc) - self.checked_at.astimezone(
            timezone.utc
        )
        if age <= timedelta(0) or age > MAX_API_SNAPSHOT_AGE:
            raise SnapshotPolicyError("Snapshot deve vencer em até 30 dias.")

    @classmethod
    def from_verification(
        cls,
        *,
        video_id: str,
        source_channel_id: str,
        privacy_status: str,
        checked_at: datetime,
        max_age: timedelta = MAX_API_SNAPSHOT_AGE,
    ) -> "ApiSnapshot":
        if checked_at.tzinfo is None or checked_at.utcoffset() is None:
            raise SnapshotPolicyError("A verificação precisa conter fuso horário.")
        if max_age <= timedelta(0) or max_age > MAX_API_SNAPSHOT_AGE:
            raise SnapshotPolicyError(
                "A retenção configurada precisa ser positiva e não passar de 30 dias."
            )
        if not video_id or not source_channel_id:
            raise SnapshotPolicyError("ID do vídeo e canal de origem são obrigatórios.")
        if privacy_status not in {"public", "private", "unlisted", "unknown"}:
            raise SnapshotPolicyError("Estado de privacidade desconhecido.")
        checked_at = checked_at.astimezone(timezone.utc)
        return cls(
            video_id=video_id,
            source_channel_id=source_channel_id,
            privacy_status=privacy_status,
            checked_at=checked_at,
            expires_at=checked_at + max_age,
        )

    def is_fresh(self, *, now: datetime) -> bool:
        if now.tzinfo is None or now.utcoffset() is None:
            raise SnapshotPolicyError("A comparação precisa conter fuso horário.")
        return now.astimezone(timezone.utc) < self.expires_at


@dataclass(frozen=True)
class EditorialAnnotation:
    """Dados de curadoria próprios; nunca inferidos de um snapshot da API."""

    video_id: str
    title: str
    summary: str
    source_name: str
    source_channel_id: str
    source_url: str
    evidence: str
    operator: str
    decision_reason: str
    approved_at: datetime | None


@dataclass(frozen=True)
class MaintainedCatalogEntry:
    snapshot: ApiSnapshot | None
    editorial: EditorialAnnotation
    suspended: bool = False
    suspension_reason: str = ""


def maintain_entry(
    entry: MaintainedCatalogEntry,
    *,
    now: datetime,
    revalidated: ApiSnapshot | None = None,
) -> MaintainedCatalogEntry:
    """Expira/suspende sem apagar curadoria nem restaurar aprovação automaticamente."""
    if now.tzinfo is None or now.utcoffset() is None:
        raise SnapshotPolicyError("A manutenção precisa de uma data com fuso horário.")
    snapshot = revalidated if revalidated is not None else entry.snapshot
    if snapshot is not None and snapshot.video_id != entry.editorial.video_id:
        raise SnapshotPolicyError("Snapshot e anotação editorial não correspondem.")

    if revalidated is not None:
        if (
            revalidated.privacy_status != "public"
            or revalidated.source_channel_id != entry.editorial.source_channel_id
            or not revalidated.is_fresh(now=now)
        ):
            return MaintainedCatalogEntry(
                snapshot=None,
                editorial=entry.editorial,
                suspended=True,
                suspension_reason="Fonte removida, privada ou alterada; revisão humana necessária.",
            )
        # Revalidação restaura apenas o fato técnico; a ficha continua suspensa
        # até uma nova decisão editorial explícita.
        if entry.suspended:
            return MaintainedCatalogEntry(
                snapshot=revalidated,
                editorial=entry.editorial,
                suspended=True,
                suspension_reason="Revalidado; aguardando liberação editorial humana.",
            )

    if snapshot is None:
        return MaintainedCatalogEntry(
            snapshot=None,
            editorial=entry.editorial,
            suspended=True,
            suspension_reason="Snapshot ausente ou eliminado; revalidar antes de exibir.",
        )

    if (
        snapshot.privacy_status != "public"
        or snapshot.source_channel_id != entry.editorial.source_channel_id
    ):
        return MaintainedCatalogEntry(
            snapshot=None,
            editorial=entry.editorial,
            suspended=True,
            suspension_reason=(
                "Privado, removido ou fonte alterada; snapshot técnico eliminado."
            ),
        )
    if not snapshot.is_fresh(now=now):
        reason = (
            "Snapshot vencido e eliminado; revalidar antes de exibir."
        )
        return MaintainedCatalogEntry(
            snapshot=None,
            editorial=entry.editorial,
            suspended=True,
            suspension_reason=reason,
        )
    return MaintainedCatalogEntry(
        snapshot=snapshot,
        editorial=entry.editorial,
        suspended=entry.suspended,
        suspension_reason=entry.suspension_reason,
    )


def release_after_revalidation(
    entry: MaintainedCatalogEntry,
    *,
    operator: str,
    reason: str,
    at: datetime,
) -> MaintainedCatalogEntry:
    """Libera ficha suspensa somente com snapshot atual e decisão humana registrada."""
    if not entry.suspended:
        return entry
    if not operator.strip() or not reason.strip():
        raise SnapshotPolicyError("Operador e justificativa de liberação são obrigatórios.")
    if at.tzinfo is None or at.utcoffset() is None:
        raise SnapshotPolicyError("A decisão precisa conter fuso horário.")
    if (
        entry.snapshot is None
        or entry.snapshot.privacy_status != "public"
        or entry.snapshot.source_channel_id != entry.editorial.source_channel_id
        or not entry.snapshot.is_fresh(now=at)
    ):
        raise SnapshotPolicyError("É necessária revalidação pública ainda válida.")
    return MaintainedCatalogEntry(
        snapshot=entry.snapshot,
        editorial=replace(
            entry.editorial,
            operator=operator.strip(),
            decision_reason=reason.strip(),
            approved_at=at.astimezone(timezone.utc),
        ),
        suspended=False,
        suspension_reason="",
    )
