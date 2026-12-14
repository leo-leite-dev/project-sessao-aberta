import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlparse

from sessao_aberta.private_pilot import API_KEY_ENV, main
from sessao_aberta.youtube_http_transport import PILOT_VIDEO_IDS


PREVIEW_FIXTURE = Path(__file__).parents[1] / "fixtures" / "private-pilot-preview.json"


class NoEnvironmentAccess:
    def get(self, name: str, default=None):
        raise AssertionError(f"Preview não deveria ler ambiente: {name}")


class FakeResponse:
    status = 200

    def __init__(self, body: bytes) -> None:
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self) -> bytes:
        return self.body


class FakeOpener:
    def __init__(self, body: bytes | None = None, error: Exception | None = None) -> None:
        self.body = body or PREVIEW_FIXTURE.read_bytes()
        self.error = error
        self.calls = []

    def __call__(self, request, timeout):
        self.calls.append((request, timeout))
        if self.error is not None:
            raise self.error
        return FakeResponse(self.body)


class PrivatePilotCliTests(unittest.TestCase):
    def test_qa_bench_generates_separate_local_fixture_without_environment_or_transport(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "private-pilot-qa-bench.html"
            standard_preview = Path(directory) / "private-pilot-preview.html"
            standard_preview.write_text("keep-standard-preview", encoding="utf-8")
            output = io.StringIO()
            with (
                patch("sessao_aberta.private_pilot.QA_BENCH_HTML_PATH", output_path),
                patch("sessao_aberta.private_pilot.PREVIEW_HTML_PATH", standard_preview),
            ):
                result = main(
                    ["--qa-bench"],
                    environ=NoEnvironmentAccess(),
                    stdout=output,
                    opener_factory=lambda: self.fail("Bancada QA não abre transporte."),
                )

            self.assertEqual(result, 0)
            html = output_path.read_text(encoding="utf-8")
            self.assertIn("Bancada local descartável de QA", html)
            self.assertIn("FakeID00001", html)
            self.assertNotIn("UPerb922QGM", html)
            self.assertIn("connect-src 'none'", html)
            self.assertEqual(
                standard_preview.read_text(encoding="utf-8"),
                "keep-standard-preview",
            )
            self.assertIn("Bancada QA local criada", output.getvalue())

    def test_qa_bench_does_not_overwrite_without_explicit_refresh(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "private-pilot-qa-bench.html"
            output_path.write_text("preserve-bench", encoding="utf-8")
            errors = io.StringIO()
            with patch(
                "sessao_aberta.private_pilot.QA_BENCH_HTML_PATH",
                output_path,
            ):
                result = main(
                    ["--qa-bench"],
                    environ=NoEnvironmentAccess(),
                    stderr=errors,
                )

            self.assertNotEqual(result, 0)
            self.assertEqual(output_path.read_text(encoding="utf-8"), "preserve-bench")
            self.assertIn("nao sera sobrescrita", errors.getvalue())

    def test_refresh_qa_bench_explicitly_replaces_only_the_bench_file(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "private-pilot-qa-bench.html"
            output_path.write_text("old-bench", encoding="utf-8")
            standard_preview = Path(directory) / "private-pilot-preview.html"
            standard_preview.write_text("keep-standard-preview", encoding="utf-8")
            output = io.StringIO()
            with (
                patch("sessao_aberta.private_pilot.QA_BENCH_HTML_PATH", output_path),
                patch("sessao_aberta.private_pilot.PREVIEW_HTML_PATH", standard_preview),
            ):
                result = main(
                    ["--refresh-qa-bench"],
                    environ=NoEnvironmentAccess(),
                    stdout=output,
                    opener_factory=lambda: self.fail("Refresh QA não abre transporte."),
                )

            self.assertEqual(result, 0)
            html = output_path.read_text(encoding="utf-8")
            self.assertIn("data-qa-navigation-log", html)
            self.assertNotEqual(html, "old-bench")
            self.assertEqual(
                standard_preview.read_text(encoding="utf-8"),
                "keep-standard-preview",
            )
            self.assertIn("Bancada QA local atualizada", output.getvalue())

    def test_default_preview_uses_fake_fixture_without_reading_environment(self) -> None:
        output = io.StringIO()
        result = main([], environ=NoEnvironmentAccess(), stdout=output)

        self.assertEqual(result, 0)
        self.assertIn("PREVIEW local", output.getvalue())
        self.assertIn("5 registros ficticios", output.getvalue())
        self.assertIn("sem rede", output.getvalue())

    def test_view_mode_writes_one_local_html_without_environment_or_network(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "private-preview.html"
            output = io.StringIO()
            with patch(
                "sessao_aberta.private_pilot.PREVIEW_HTML_PATH",
                output_path,
            ):
                result = main(
                    ["--view"],
                    environ=NoEnvironmentAccess(),
                    stdout=output,
                    opener_factory=lambda: self.fail("View não abre transporte."),
                )

            self.assertEqual(result, 0)
            html = output_path.read_text(encoding="utf-8")
            self.assertIn("Sessão Aberta", html)
            self.assertIn("Histórias inteiras", html)
            self.assertIn("fake-candidate-001", html)
            self.assertIn("connect-src 'none'", html)
            self.assertNotIn("UPerb922QGM", html)
            self.assertIn("iframe", html.lower())  # A página avisa que não usa iframe.
            self.assertIn("Preview HTML local criado", output.getvalue())

    def test_view_mode_does_not_overwrite_an_existing_local_file(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "private-preview.html"
            output_path.write_text("preserve-me", encoding="utf-8")
            errors = io.StringIO()
            with patch(
                "sessao_aberta.private_pilot.PREVIEW_HTML_PATH",
                output_path,
            ):
                result = main(
                    ["--view"],
                    environ=NoEnvironmentAccess(),
                    stderr=errors,
                )

            self.assertNotEqual(result, 0)
            self.assertEqual(output_path.read_text(encoding="utf-8"), "preserve-me")
            self.assertIn("nao sera sobrescrito", errors.getvalue())

    def test_refresh_view_explicitly_replaces_the_existing_generated_page(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "private-preview.html"
            output_path.write_text("old generated preview", encoding="utf-8")
            output = io.StringIO()
            with patch(
                "sessao_aberta.private_pilot.PREVIEW_HTML_PATH",
                output_path,
            ):
                result = main(
                    ["--refresh-view"],
                    environ=NoEnvironmentAccess(),
                    stdout=output,
                    opener_factory=lambda: self.fail("Refresh local não abre transporte."),
                )

            self.assertEqual(result, 0)
            html = output_path.read_text(encoding="utf-8")
            self.assertIn("Histórias inteiras", html)
            self.assertIn("fake-candidate-trailer-001", html)
            self.assertIn("data-view-tab", html)
            self.assertNotIn("UPerb922QGM", html)
            self.assertNotIn("MF1qEhBSfq4", html)
            self.assertIn("Preview HTML local atualizado", output.getvalue())

    def test_live_mode_without_process_credential_fails_before_opener(self) -> None:
        opener_calls = []
        output = io.StringIO()
        errors = io.StringIO()

        result = main(
            ["--live"],
            environ={},
            stdout=output,
            stderr=errors,
            opener_factory=lambda: opener_calls.append("opened"),
        )

        self.assertNotEqual(result, 0)
        self.assertIn(API_KEY_ENV, errors.getvalue())
        self.assertEqual(opener_calls, [])

    def test_live_mode_uses_one_fake_http_request_for_exact_allowlist(self) -> None:
        opener = FakeOpener()
        output = io.StringIO()
        result = main(
            ["--live"],
            environ={API_KEY_ENV: "fake-cli-key"},
            stdout=output,
            opener_factory=lambda: opener,
        )

        self.assertEqual(result, 0)
        self.assertEqual(len(opener.calls), 1)
        request, _ = opener.calls[0]
        self.assertEqual(request.get_header("X-goog-api-key"), "fake-cli-key")
        self.assertNotIn("fake-cli-key", request.full_url)
        self.assertEqual(
            parse_qs(urlparse(request.full_url).query)["id"],
            [",".join(PILOT_VIDEO_IDS)],
        )
        self.assertNotIn("fake-cli-key", output.getvalue())

    def test_key_argument_is_not_supported(self) -> None:
        opener_calls = []
        errors = io.StringIO()

        with self.assertRaises(SystemExit):
            main(
                ["--live", "--api-key", "fake-cli-key"],
                environ={API_KEY_ENV: "fake-env-key"},
                stderr=errors,
                opener_factory=lambda: opener_calls.append("opened"),
            )

        self.assertEqual(opener_calls, [])
        self.assertNotIn("fake-cli-key", errors.getvalue())
        self.assertIn("opcoes nao suportadas", errors.getvalue())

    def test_api_error_that_contains_key_is_redacted_from_cli_output(self) -> None:
        fake_key = "fake-cli-key"
        body = json.dumps(
            {"error": {"errors": [{"reason": fake_key}], "message": fake_key}}
        ).encode("utf-8")
        error = HTTPError(
            url="https://www.googleapis.com/youtube/v3/videos",
            code=403,
            msg="Forbidden",
            hdrs=None,
            fp=io.BytesIO(body),
        )
        opener = FakeOpener(error=error)
        output = io.StringIO()
        errors = io.StringIO()

        result = main(
            ["--live"],
            environ={API_KEY_ENV: fake_key},
            stdout=output,
            stderr=errors,
            opener_factory=lambda: opener,
        )

        self.assertNotEqual(result, 0)
        self.assertEqual(len(opener.calls), 1)
        self.assertNotIn(fake_key, output.getvalue())
        self.assertNotIn(fake_key, errors.getvalue())
        self.assertIn("redigidos", errors.getvalue())

    def test_redirect_response_is_not_retried_or_logged_with_secret(self) -> None:
        fake_key = "fake-redirect-key"
        body = json.dumps(
            {"error": {"message": fake_key}}
        ).encode("utf-8")
        redirect = HTTPError(
            url="https://www.googleapis.com/youtube/v3/videos",
            code=302,
            msg="Found",
            hdrs={"Location": "https://redirect.invalid/"},
            fp=io.BytesIO(body),
        )
        opener = FakeOpener(error=redirect)
        errors = io.StringIO()

        result = main(
            ["--live"],
            environ={API_KEY_ENV: fake_key},
            stderr=errors,
            opener_factory=lambda: opener,
        )

        self.assertNotEqual(result, 0)
        self.assertEqual(len(opener.calls), 1)
        self.assertNotIn(fake_key, errors.getvalue())
        self.assertIn("redigidos", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
