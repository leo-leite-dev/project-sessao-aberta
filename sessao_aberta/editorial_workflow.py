"""Regras reutilizáveis de curadoria manual; não consulta nem persiste dados externos."""

from dataclasses import asdict, dataclass, replace
from datetime import datetime, timedelta, timezone
from enum import StrEnum
import json
from urllib.parse import urlparse

EDITORIAL_EVIDENCE_MAX_AGE = timedelta(days=30)


class EditorialStatus(StrEnum):
    DISCOVERED = "discovered"
    CANDIDATE = "candidate"
    REVIEW = "review"
    APPROVED = "approved"
    REJECTED = "rejected"
    SUSPENDED = "suspended"


class EditorialWorkflowError(RuntimeError):
    pass


class InvalidEditorialTransition(EditorialWorkflowError):
    pass


class InsufficientEditorialEvidence(EditorialWorkflowError):
    pass


@dataclass(frozen=True)
class EditorialRecord:
    """Notas próprias separadas do snapshot/API; URLs são referências, não requests."""

    video_id: str
    title: str
    status: EditorialStatus
    source_name: str
    source_url: str
    source_checked_at: datetime | None
    evidence: str
    operator: str
    complete: bool | None
    authorized_source: bool | None
    upload_kind: str
    public: bool
    removed: bool
    duplicate_of: str | None = None
    decision_reason: str = ""


@dataclass(frozen=True)
class EditorialDecision:
    video_id: str
    previous_status: EditorialStatus
    new_status: EditorialStatus
    reason: str
    operator: str
    decided_at: datetime
    source_name: str
    source_url: str
    source_checked_at: datetime | None
    evidence: str


class EditorialWorkflow:
    """Transições fail-closed e trilha de decisão efêmera da sessão do operador."""

    def __init__(self, records: list[EditorialRecord]) -> None:
        by_id = {record.video_id: record for record in records}
        if len(by_id) != len(records):
            raise ValueError("A fila contém IDs duplicados.")
        self._records = by_id
        self._decisions: list[EditorialDecision] = []

    @property
    def records(self) -> tuple[EditorialRecord, ...]:
        return tuple(self._records.values())

    @property
    def decisions(self) -> tuple[EditorialDecision, ...]:
        return tuple(self._decisions)

    def record(self, video_id: str) -> EditorialRecord:
        try:
            return self._records[video_id]
        except KeyError:
            raise KeyError("Registro editorial não encontrado.") from None

    def register_candidate(
        self,
        record: EditorialRecord,
        *,
        operator: str,
        at: datetime | None = None,
    ) -> EditorialRecord:
        if record.status is not EditorialStatus.DISCOVERED:
            raise InvalidEditorialTransition(
                "Um candidato novo precisa iniciar como descoberto."
            )
        if not operator.strip():
            raise ValueError("Operador é obrigatório.")
        if at is not None and (at.tzinfo is None or at.utcoffset() is None):
            raise ValueError("A data da decisão precisa conter fuso horário.")
        if record.video_id in self._records:
            raise ValueError("ID já existe na fila editorial.")
        self._records[record.video_id] = record
        return self._transition(
            record.video_id,
            expected=(EditorialStatus.DISCOVERED,),
            new_status=EditorialStatus.CANDIDATE,
            reason="Candidato registrado para triagem humana.",
            operator=operator,
            at=at,
        )

    def begin_review(
        self,
        video_id: str,
        *,
        operator: str,
        at: datetime | None = None,
    ) -> EditorialRecord:
        return self._transition(
            video_id,
            expected=(EditorialStatus.CANDIDATE,),
            new_status=EditorialStatus.REVIEW,
            reason="Revisão humana iniciada.",
            operator=operator,
            at=at,
        )

    def approve(
        self,
        video_id: str,
        *,
        operator: str,
        reason: str,
        at: datetime | None = None,
    ) -> EditorialRecord:
        record = self.record(video_id)
        reference_time = (at or datetime.now(timezone.utc)).astimezone(timezone.utc)
        source_checked = record.source_checked_at
        if (
            record.complete is not True
            or record.authorized_source is not True
            or record.upload_kind != "common_video"
            or record.public is not True
            or record.removed is not False
            or record.duplicate_of is not None
            or not record.source_name.strip()
            or urlparse(record.source_url).scheme != "https"
            or not urlparse(record.source_url).netloc
            or not record.evidence.strip()
            or source_checked is None
            or source_checked.tzinfo is None
            or source_checked.utcoffset() is None
            or reference_time - source_checked.astimezone(timezone.utc)
            > EDITORIAL_EVIDENCE_MAX_AGE
            or source_checked.astimezone(timezone.utc) > reference_time
        ):
            raise InsufficientEditorialEvidence(
                "Aprovação exige evidência humana completa, recente e sem duplicidade."
            )
        return self._transition(
            video_id,
            expected=(EditorialStatus.REVIEW,),
            new_status=EditorialStatus.APPROVED,
            reason=reason,
            operator=operator,
            at=at,
        )

    def reject(
        self,
        video_id: str,
        *,
        operator: str,
        reason: str,
        at: datetime | None = None,
    ) -> EditorialRecord:
        return self._transition(
            video_id,
            expected=(EditorialStatus.CANDIDATE, EditorialStatus.REVIEW),
            new_status=EditorialStatus.REJECTED,
            reason=reason,
            operator=operator,
            at=at,
        )

    def suspend(
        self,
        video_id: str,
        *,
        operator: str,
        reason: str,
        at: datetime | None = None,
    ) -> EditorialRecord:
        return self._transition(
            video_id,
            expected=(EditorialStatus.APPROVED,),
            new_status=EditorialStatus.SUSPENDED,
            reason=reason,
            operator=operator,
            at=at,
        )

    def correct_source_link(
        self,
        video_id: str,
        *,
        source_url: str,
        operator: str,
        reason: str,
        at: datetime | None = None,
    ) -> EditorialRecord:
        """Corrige link, suspende a ficha e exige nova conferência editorial."""
        parsed = urlparse(source_url)
        if parsed.scheme != "https" or not parsed.netloc:
            raise ValueError("A fonte corrigida precisa ser uma URL HTTPS.")
        if not reason.strip():
            raise ValueError("A justificativa da correção é obrigatória.")
        record = self._transition(
            video_id,
            expected=(EditorialStatus.APPROVED,),
            new_status=EditorialStatus.SUSPENDED,
            reason=f"Link corrigido; revalidar antes de republicar. {reason.strip()}",
            operator=operator,
            at=at,
        )
        updated = replace(
            record,
            source_url=source_url,
            source_checked_at=None,
        )
        self._records[video_id] = updated
        return updated

    def export_decision_log(self) -> str:
        """Exporta só decisões editoriais, nunca payload bruto da API ou credenciais."""
        return json.dumps(
            [
                {
                    **asdict(decision),
                    "source_checked_at": (
                        decision.source_checked_at.isoformat()
                        if decision.source_checked_at is not None
                        else None
                    ),
                    "previous_status": decision.previous_status.value,
                    "new_status": decision.new_status.value,
                    "decided_at": decision.decided_at.isoformat(),
                }
                for decision in self._decisions
            ],
            ensure_ascii=False,
            separators=(",", ":"),
        )

    def _transition(
        self,
        video_id: str,
        *,
        expected: tuple[EditorialStatus, ...],
        new_status: EditorialStatus,
        reason: str,
        operator: str,
        at: datetime | None,
    ) -> EditorialRecord:
        record = self.record(video_id)
        if record.status not in expected:
            raise InvalidEditorialTransition(
                f"Transição não permitida: {record.status.value} → {new_status.value}."
            )
        if not operator.strip() or not reason.strip():
            raise ValueError("Operador e justificativa são obrigatórios.")
        decided_at = at or datetime.now(timezone.utc)
        if decided_at.tzinfo is None:
            raise ValueError("A data da decisão precisa conter fuso horário.")

        updated = replace(
            record,
            status=new_status,
            operator=operator.strip(),
            decision_reason=reason.strip(),
        )
        self._records[video_id] = updated
        self._decisions.append(
            EditorialDecision(
                video_id=video_id,
                previous_status=record.status,
                new_status=new_status,
                reason=reason.strip(),
                operator=operator.strip(),
                decided_at=decided_at.astimezone(timezone.utc),
                source_name=record.source_name,
                source_url=record.source_url,
                source_checked_at=record.source_checked_at,
                evidence=record.evidence,
            )
        )
        return updated
