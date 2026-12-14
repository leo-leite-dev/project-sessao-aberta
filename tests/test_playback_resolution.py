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
    is_catalog_eligible,
)
from sessao_aberta.playback_resolution import (
    PlaybackAction,
    resolve_playback,
)


FIXTURE = Path(__file__).parents[1] / "fixtures" / "playback-scenarios.json"


def load_scenarios() -> dict[str, Candidate]:
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    scenarios = {}
    for name, item in data.items():
        if name.startswith("_"):
            continue
        scenarios[name] = Candidate(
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
        )
    return scenarios


class PlaybackResolutionTests(unittest.TestCase):
    def test_success_uses_official_embed_only_after_user_action(self) -> None:
        film = load_scenarios()["embeddable"]

        result = resolve_playback(film)

        self.assertTrue(result.catalog_visible)
        self.assertEqual(result.action, PlaybackAction.EMBED_OFFICIAL)
        self.assertTrue(result.requires_user_action)
        self.assertEqual(result.player_video_id, film.id)
        self.assertIn("youtube.com/watch", result.official_url)
        self.assertTrue(is_catalog_eligible(film))

    def test_embedding_block_returns_official_link_and_keeps_film_listed(self) -> None:
        film = load_scenarios()["embedding_blocked"]

        result = resolve_playback(film)

        self.assertTrue(result.catalog_visible)
        self.assertEqual(result.action, PlaybackAction.OPEN_OFFICIAL)
        self.assertIsNone(result.player_video_id)
        self.assertEqual(result.official_url, f"https://www.youtube.com/watch?v={film.id}")
        self.assertIn("incorporação", result.message.lower())

    def test_regional_unavailability_offers_link_without_dropping_catalog_item(self) -> None:
        film = load_scenarios()["region_unavailable"]

        result = resolve_playback(film)

        self.assertTrue(result.catalog_visible)
        self.assertEqual(result.action, PlaybackAction.OPEN_OFFICIAL)
        self.assertIsNotNone(result.official_url)
        self.assertIn("restrição", result.message.lower())

    def test_payment_state_does_not_remove_film_or_promise_free_playback(self) -> None:
        film = load_scenarios()["paid"]

        result = resolve_playback(film)

        self.assertTrue(result.catalog_visible)
        self.assertEqual(result.action, PlaybackAction.OPEN_OFFICIAL)
        self.assertIn("pagamento", result.message.lower())
        self.assertTrue(is_catalog_eligible(film))

    def test_removed_video_is_not_listed_and_has_no_fallback_link(self) -> None:
        film = load_scenarios()["removed"]

        result = resolve_playback(film)

        self.assertFalse(result.catalog_visible)
        self.assertEqual(result.action, PlaybackAction.NOT_LISTED)
        self.assertIsNone(result.official_url)
        self.assertIsNone(result.player_video_id)


if __name__ == "__main__":
    unittest.main()
