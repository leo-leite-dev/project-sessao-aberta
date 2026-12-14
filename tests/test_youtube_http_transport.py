import json
from io import BytesIO
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlparse
from urllib.request import Request

from sessao_aberta.youtube_http_transport import (
    MissingApiKey,
    NoRedirectHandler,
    PilotCommandRequired,
    PilotRequestAlreadyUsed,
    TransportDisabled,
    UnapprovedVideoIds,
    YouTubeDataHttpTransport,
)


FIXTURE = Path(__file__).parents[1] / "fixtures" / "youtube-http-response.json"
FAKE_IDS = ("fixture-video-a", "fixture-video-b")


class FakeResponse:
    status = 200

    def __init__(self) -> None:
        self.body = json.dumps(
            json.loads(FIXTURE.read_text(encoding="utf-8"))
        ).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self) -> bytes:
        return self.body


class FakeOpener:
    def __init__(self, response=None, raises: Exception | None = None) -> None:
        self.response = response or FakeResponse()
        self.raises = raises
        self.calls = []

    def __call__(self, request, timeout):
        self.calls.append((request, timeout))
        if self.raises is not None:
            raise self.raises
        return self.response


class YouTubeDataHttpTransportTests(unittest.TestCase):
    def test_redirect_handler_refuses_redirect_without_forwarding_request(self) -> None:
        request = Request(
            "https://www.googleapis.com/youtube/v3/videos",
            headers={"x-goog-api-key": "fake-key"},
            method="GET",
        )
        handler = NoRedirectHandler()

        redirected = handler.redirect_request(
            request,
            FakeResponse(),
            302,
            "Found",
            {"Location": "https://redirect.invalid/"},
            "https://redirect.invalid/",
        )

        self.assertIsNone(redirected)

    def test_transport_is_disabled_by_default_without_opening_a_connection(self) -> None:
        opener = FakeOpener()
        transport = YouTubeDataHttpTransport(
            opener=opener,
            allowed_video_ids=FAKE_IDS,
        )

        with self.assertRaises(TransportDisabled):
            transport.get(
                "videos.list",
                {"part": "snippet,status,contentDetails", "id": "fixture-video-a"},
            )
        self.assertEqual(opener.calls, [])

    def test_enabled_transport_without_process_injected_key_fails_closed(self) -> None:
        opener = FakeOpener()
        transport = YouTubeDataHttpTransport(
            enabled=True,
            explicit_private_pilot_command=True,
            opener=opener,
            allowed_video_ids=FAKE_IDS,
        )

        with self.assertRaises(MissingApiKey):
            transport.get(
                "videos.list",
                {
                    "part": "snippet,status,contentDetails",
                    "id": "fixture-video-a,fixture-video-b",
                },
            )
        self.assertEqual(opener.calls, [])

    def test_enabling_requires_explicit_private_pilot_command(self) -> None:
        opener = FakeOpener()

        with self.assertRaises(PilotCommandRequired):
            YouTubeDataHttpTransport(
                enabled=True,
                api_key="fake-key",
                opener=opener,
                allowed_video_ids=FAKE_IDS,
            )
        self.assertEqual(opener.calls, [])

    def test_enabled_transport_puts_key_in_header_and_returns_fake_json(self) -> None:
        opener = FakeOpener()
        transport = YouTubeDataHttpTransport(
            enabled=True,
            explicit_private_pilot_command=True,
            api_key="fake-key-not-a-secret",
            opener=opener,
            allowed_video_ids=FAKE_IDS,
        )

        result = transport.get(
            "videos.list",
            {
                "part": "snippet,status,contentDetails",
                "id": "fixture-video-a,fixture-video-b",
            },
        )

        request, timeout = opener.calls[0]
        self.assertEqual(request.get_header("X-goog-api-key"), "fake-key-not-a-secret")
        self.assertNotIn("fake-key-not-a-secret", request.full_url)
        self.assertEqual(urlparse(request.full_url).hostname, "www.googleapis.com")
        self.assertEqual(urlparse(request.full_url).path, "/youtube/v3/videos")
        self.assertEqual(
            parse_qs(urlparse(request.full_url).query)["id"],
            ["fixture-video-a,fixture-video-b"],
        )
        self.assertGreater(timeout, 0)
        self.assertEqual(result["items"][0]["id"], "fixture-video-a")

    def test_rejects_non_video_endpoint_and_ids_outside_the_allowlist(self) -> None:
        opener = FakeOpener()
        transport = YouTubeDataHttpTransport(
            enabled=True,
            explicit_private_pilot_command=True,
            api_key="fake-key",
            opener=opener,
            allowed_video_ids=FAKE_IDS,
        )
        params = {
            "part": "snippet,status,contentDetails",
            "id": "fixture-video-a,fixture-video-b",
        }

        with self.assertRaises(UnapprovedVideoIds):
            transport.get("search.list", params)
        with self.assertRaises(UnapprovedVideoIds):
            transport.get(
                "videos.list",
                {"part": params["part"], "id": "not-allowlisted"},
            )
        self.assertEqual(opener.calls, [])

    def test_transport_does_not_retry_or_allow_second_request(self) -> None:
        opener = FakeOpener(raises=TimeoutError("fake-key must not leak"))
        transport = YouTubeDataHttpTransport(
            enabled=True,
            explicit_private_pilot_command=True,
            api_key="fake-key",
            opener=opener,
            allowed_video_ids=FAKE_IDS,
        )
        params = {
            "part": "snippet,status,contentDetails",
            "id": "fixture-video-a,fixture-video-b",
        }

        with self.assertRaises(TimeoutError) as raised:
            transport.get("videos.list", params)
        self.assertNotIn("fake-key", str(raised.exception))
        with self.assertRaises(PilotRequestAlreadyUsed):
            transport.get("videos.list", params)
        self.assertEqual(len(opener.calls), 1)

    def test_http_api_error_body_is_returned_without_retry(self) -> None:
        error_body = json.dumps(
            {"error": {"errors": [{"reason": "quotaExceeded"}]}}
        ).encode("utf-8")
        http_error = HTTPError(
            url="https://www.googleapis.com/youtube/v3/videos",
            code=403,
            msg="Forbidden",
            hdrs=None,
            fp=BytesIO(error_body),
        )
        opener = FakeOpener(raises=http_error)
        transport = YouTubeDataHttpTransport(
            enabled=True,
            explicit_private_pilot_command=True,
            api_key="fake-key",
            opener=opener,
            allowed_video_ids=FAKE_IDS,
        )

        result = transport.get(
            "videos.list",
            {
                "part": "snippet,status,contentDetails",
                "id": "fixture-video-a,fixture-video-b",
            },
        )

        self.assertEqual(result["error"]["errors"][0]["reason"], "quotaExceeded")
        self.assertEqual(len(opener.calls), 1)


if __name__ == "__main__":
    unittest.main()
