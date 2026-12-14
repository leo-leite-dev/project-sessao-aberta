import json
import unittest
from pathlib import Path

from sessao_aberta.youtube_api_adapter import (
    AdapterTimeout,
    InvalidResponse,
    OfficialYouTubeAdapter,
    QuotaExhausted,
    SourceNotApproved,
)


FIXTURE = Path(__file__).parents[1] / "fixtures" / "youtube-api-fixtures.json"


class FixtureTransport:
    def __init__(self) -> None:
        data = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.search_pages = list(data["search_pages"])
        self.video_details = data["video_details"]
        self.calls: list[tuple[str, dict[str, str]]] = []

    def get(self, path: str, params: dict[str, str]) -> dict:
        self.calls.append((path, params))
        if path == "search.list":
            return self.search_pages.pop(0)
        if path == "videos.list":
            return {"items": self.video_details}
        raise AssertionError(f"Endpoint inesperado na simulação: {path}")


class StaticTransport:
    def __init__(self, response: object, raises: Exception | None = None) -> None:
        self.response = response
        self.raises = raises
        self.calls: list[tuple[str, dict[str, str]]] = []

    def get(self, path: str, params: dict[str, str]) -> object:
        self.calls.append((path, params))
        if self.raises is not None:
            raise self.raises
        return self.response


class OfficialYouTubeAdapterTests(unittest.TestCase):
    def test_rejects_a_source_outside_the_allowlist_without_transport_calls(self) -> None:
        transport = FixtureTransport()
        adapter = OfficialYouTubeAdapter(
            transport=transport,
            approved_sources={"source-fixture": "fake-authorized-channel"},
        )

        with self.assertRaises(SourceNotApproved):
            adapter.discover_ids("unapproved-source")
        self.assertEqual(transport.calls, [])

    def test_maps_simulated_quota_error(self) -> None:
        transport = StaticTransport(
            {"error": {"errors": [{"reason": "quotaExceeded"}]}}
        )
        adapter = OfficialYouTubeAdapter(
            transport=transport,
            approved_sources={"source-fixture": "fake-authorized-channel"},
        )

        with self.assertRaises(QuotaExhausted):
            adapter.discover_ids("source-fixture")

    def test_maps_transport_timeout(self) -> None:
        transport = StaticTransport({}, raises=TimeoutError("fixture timeout"))
        adapter = OfficialYouTubeAdapter(
            transport=transport,
            approved_sources={"source-fixture": "fake-authorized-channel"},
        )

        with self.assertRaises(AdapterTimeout):
            adapter.discover_ids("source-fixture")

    def test_rejects_invalid_search_response(self) -> None:
        transport = StaticTransport({"items": "not-a-list"})
        adapter = OfficialYouTubeAdapter(
            transport=transport,
            approved_sources={"source-fixture": "fake-authorized-channel"},
        )

        with self.assertRaises(InvalidResponse):
            adapter.discover_ids("source-fixture")

    def test_stops_search_after_configured_page_limit(self) -> None:
        transport = FixtureTransport()
        adapter = OfficialYouTubeAdapter(
            transport=transport,
            approved_sources={"source-fixture": "fake-authorized-channel"},
            max_pages=1,
            page_size=3,
        )

        self.assertEqual(adapter.discover_ids("source-fixture"), ("fake-video-001",))
        self.assertEqual(
            sum(path == "search.list" for path, _ in transport.calls),
            1,
        )

    def test_discovers_and_verifies_public_ids_from_an_allowlisted_source(self) -> None:
        transport = FixtureTransport()
        adapter = OfficialYouTubeAdapter(
            transport=transport,
            approved_sources={"source-fixture": "fake-authorized-channel"},
            max_pages=2,
            page_size=3,
        )

        self.assertEqual(
            adapter.discover_ids("source-fixture"),
            ("fake-video-001", "fake-video-002"),
        )
        search_calls = [params for path, params in transport.calls if path == "search.list"]
        self.assertEqual(len(search_calls), 2)
        self.assertEqual(search_calls[0]["channelId"], "fake-authorized-channel")
        self.assertEqual(search_calls[0]["type"], "video")
        self.assertEqual(search_calls[1]["pageToken"], "fake-next-page")
        self.assertTrue(all("regionCode" not in params for params in search_calls))
        self.assertTrue(all("videoType" not in params for params in search_calls))
        self.assertEqual(
            [params["id"] for path, params in transport.calls if path == "videos.list"],
            ["fake-video-001,fake-video-removed,fake-video-002,fake-video-private,fake-video-foreign"],
        )


if __name__ == "__main__":
    unittest.main()
