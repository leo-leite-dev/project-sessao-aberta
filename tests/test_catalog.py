import json
import unittest
from pathlib import Path

from sessao_aberta.catalog import (
    Candidate,
    Decision,
    PlaybackInfo,
    PlaybackStatus,
    PriceStatus,
    UploadKind,
    catalog_items,
    is_catalog_eligible,
)


FIXTURE = Path(__file__).parents[1] / "fixtures" / "catalog-samples.json"


def load_candidates() -> list[Candidate]:
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    return [
        Candidate(
            id=item["id"],
            title=item["title"],
            decision=Decision(item["decision"]),
            reason=item["reason"],
            complete=item["complete"],
            authorized_source=item["authorized_source"],
            upload_kind=UploadKind(item["upload_kind"]),
            public=item["public"],
            removed=item["removed"],
            playback=PlaybackInfo(
                status=PlaybackStatus(item["playback"]["status"]),
                price=PriceStatus(item["playback"]["price"]),
            ),
            duration_minutes=item["duration_minutes"],
        )
        for group in ("approved", "rejected", "uncertain")
        for item in data[group]
    ]


class CatalogFilterTests(unittest.TestCase):
    def test_only_approved_complete_authorized_common_public_uploads_are_listed(self) -> None:
        items = catalog_items(load_candidates())
        self.assertEqual(
            {item.id for item in items},
            {
                "fake-approved-001",
                "fake-approved-002",
                "fake-approved-003",
                "fake-approved-004",
                "fake-approved-005",
            },
        )

    def test_price_and_player_region_status_do_not_decide_catalog_eligibility(self) -> None:
        items = catalog_items(load_candidates())
        by_id = {item.id: item for item in items}
        self.assertEqual(by_id["fake-approved-003"].playback.price, PriceStatus.UNKNOWN)
        self.assertEqual(
            by_id["fake-approved-003"].playback.status,
            PlaybackStatus.EMBEDDING_BLOCKED,
        )
        self.assertEqual(by_id["fake-approved-004"].playback.price, PriceStatus.PAYMENT_REQUIRED)
        self.assertEqual(
            by_id["fake-approved-005"].playback.status,
            PlaybackStatus.REGION_BLOCKED,
        )

    def test_title_claim_does_not_override_rejection_or_uncertainty(self) -> None:
        items = load_candidates()
        deceptive = [
            item
            for item in items
            if "Filme completo" in item.title
            or "Integral" in item.title
            or "longa confirmado" in item.title.lower()
        ]
        self.assertTrue(deceptive)
        self.assertTrue(all(not is_catalog_eligible(item) for item in deceptive))

    def test_duration_is_not_a_fixed_eligibility_threshold(self) -> None:
        items = catalog_items(load_candidates())
        self.assertIn(38, {item.duration_minutes for item in items})
        self.assertIn(147, {item.duration_minutes for item in items})

    def test_store_nonfilm_incomplete_private_and_removed_items_stay_out(self) -> None:
        excluded = {
            item.id: item
            for item in load_candidates()
            if item.decision is not Decision.APPROVED
        }
        for item_id in (
            "fake-rejected-001",  # trailer
            "fake-rejected-002",  # resumo
            "fake-rejected-004",  # episódio
            "fake-rejected-005",  # música
            "fake-rejected-006",  # clipe
            "fake-rejected-007",  # vídeo genérico
            "fake-rejected-008",  # loja YouTube Filmes
            "fake-rejected-009",  # removido
            "fake-rejected-010",  # privado
            "fake-rejected-011",  # incompleto
        ):
            with self.subTest(item_id=item_id):
                self.assertFalse(is_catalog_eligible(excluded[item_id]))

    def test_each_required_editorial_or_upload_condition_fails_closed(self) -> None:
        approved = next(item for item in load_candidates() if item.decision is Decision.APPROVED)
        invalid_variants = (
            {"decision": Decision.UNCERTAIN},
            {"complete": None},
            {"complete": False},
            {"authorized_source": None},
            {"authorized_source": False},
            {"upload_kind": UploadKind.YOUTUBE_FILMES_STORE},
            {"public": False},
            {"removed": True},
        )
        for overrides in invalid_variants:
            with self.subTest(overrides=overrides):
                self.assertFalse(
                    is_catalog_eligible(
                        Candidate(**{**approved.__dict__, **overrides})
                    )
                )


if __name__ == "__main__":
    unittest.main()
