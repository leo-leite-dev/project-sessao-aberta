import unittest
from dataclasses import replace
from html.parser import HTMLParser

from sessao_aberta.catalog import (
    Candidate,
    Decision,
    PlaybackInfo,
    PlaybackStatus,
    UploadKind,
)
from sessao_aberta.playback_resolution import PlaybackAction, resolve_playback
from sessao_aberta.private_preview import (
    build_official_watch_url,
    render_editorial_sample,
    render_private_preview,
)


FAKE_EDITORIAL_VIDEO_ID = "FakeID00001"


class PreviewInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tags: list[tuple[str, dict[str, str | None]]] = []

    def handle_starttag(self, tag, attrs) -> None:
        self.tags.append((tag, dict(attrs)))


class NavigationInterceptor:
    """Captures an anchor destination for the test without resolving or opening it."""

    def __init__(self) -> None:
        self.destinations: list[str] = []

    def intercept_user_activation(self, anchor: dict[str, str | None]) -> None:
        self.destinations.append(anchor["href"] or "")


class PrivatePreviewTests(unittest.TestCase):
    def test_qa_bench_uses_fake_data_and_records_destinations_without_navigation_or_network(self) -> None:
        html = render_private_preview(qa_bench=True)
        inspector = PreviewInspector()
        inspector.feed(html)

        destinations = [
            attrs
            for tag, attrs in inspector.tags
            if tag == "button" and "data-qa-destination" in attrs
        ]
        anchors = [
            attrs for tag, attrs in inspector.tags if tag == "a"
        ]
        self.assertEqual(len(destinations), 4)
        self.assertEqual(
            {attrs.get("data-video-id") for attrs in destinations},
            {f"FakeID0000{index}" for index in range(1, 5)},
        )
        self.assertEqual(
            {attrs.get("data-qa-destination") for attrs in destinations},
            {
                f"https://www.youtube.com/watch?v=FakeID0000{index}"
                for index in range(1, 5)
            },
        )
        self.assertTrue(all(attrs.get("type") == "button" for attrs in destinations))
        self.assertTrue(all((attrs.get("href") is None) for attrs in destinations))
        self.assertEqual([attrs.get("href") for attrs in anchors], ["#conteudo"])
        self.assertIn("Bancada local descartável de QA", html)
        self.assertIn("data-qa-navigation-log", html)
        self.assertIn("entry.textContent", html)
        self.assertIn("connect-src 'none'", html)
        self.assertIn("default-src 'none'", html)
        self.assertIn("script-src 'unsafe-inline'", html)
        self.assertIn("style-src 'unsafe-inline'", html)
        self.assertIn("button:focus-visible", html)
        self.assertIn("aria-expanded=\"false\"", html)
        self.assertNotIn("Stalker", html)
        self.assertNotIn("UPerb922QGM", html)
        self.assertNotIn("href=\"https://", html)
        for tag, attrs in inspector.tags:
            with self.subTest(tag=tag):
                self.assertNotIn(tag, {"iframe", "video", "audio", "img", "source", "object", "embed", "link"})
                self.assertNotIn("src", attrs)
                self.assertNotIn("srcset", attrs)
                self.assertNotIn("poster", attrs)
        for forbidden in (
            "fetch(",
            "xmlhttprequest",
            "websocket(",
            "window.open(",
            "location.href",
            "autoplay",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, html.lower())

    def editorial_candidate(self) -> Candidate:
        return Candidate(
            id=FAKE_EDITORIAL_VIDEO_ID,
            title="Filme fictício da atualização",
            decision=Decision.APPROVED,
            reason="resposta fictícia aprovada",
            complete=True,
            authorized_source=True,
            upload_kind=UploadKind.COMMON_VIDEO,
            public=True,
            removed=False,
        )

    def editorial_record(self) -> dict[str, object]:
        return {
            "title": "Filme fictício da atualização",
            "youtube_id": FAKE_EDITORIAL_VIDEO_ID,
            "sources": [
                "https://example.invalid/editorial-source",
                f"https://www.youtube.com/watch?v={FAKE_EDITORIAL_VIDEO_ID}",
            ],
        }

    def editorial_sample_with_four_fictional_responses(
        self,
    ) -> list[tuple[Candidate, dict[str, object]]]:
        base = self.editorial_candidate()
        sample = []
        for index in range(1, 5):
            video_id = f"FakeID0000{index}"
            candidate = replace(
                base,
                id=video_id,
                title=f"Filme fictício {index}",
            )
            record = {
                "title": candidate.title,
                "youtube_id": video_id,
                "sources": [
                    "https://example.invalid/editorial-source",
                    f"https://www.youtube.com/watch?v={video_id}",
                ],
            }
            sample.append((candidate, record))
        return sample

    def test_editorial_sample_empty_state_and_single_approved_restoration(self) -> None:
        current_sample = self.editorial_sample_with_four_fictional_responses()
        removed_sample = [
            (replace(candidate, removed=True), record)
            for candidate, record in current_sample
        ]

        empty_html = render_editorial_sample(removed_sample)

        self.assertIn("Não há filmes aprovados no momento.", empty_html)
        self.assertIn('role="status"', empty_html)
        for forbidden in (
            "editorial-card",
            "data-official-youtube-link",
            "https://",
            "data-simulated-player",
            "<iframe",
            "<video",
            "<audio",
            "<button",
            "abrir no youtube",
            "recomend",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, empty_html.lower())

        restored_html = render_editorial_sample([current_sample[2]])
        inspector = PreviewInspector()
        inspector.feed(restored_html)
        cards = [
            attrs
            for tag, attrs in inspector.tags
            if tag == "article" and "editorial-card" in (attrs.get("class") or "")
        ]
        links = [
            attrs
            for tag, attrs in inspector.tags
            if tag == "a" and "data-official-youtube-link" in attrs
        ]
        self.assertEqual(len(cards), 1)
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0].get("data-video-id"), "FakeID00003")
        self.assertIn("Filme fictício 3", restored_html)
        for video_id in ("FakeID00001", "FakeID00002", "FakeID00004"):
            self.assertNotIn(video_id, restored_html)

    def test_editorial_sample_updates_become_empty_state_for_removed_private_or_suspended_video(self) -> None:
        current = self.editorial_candidate()
        record = self.editorial_record()
        self.assertIn(
            'data-official-youtube-link',
            render_editorial_sample([(current, record)]),
        )

        updated_responses = {
            "removed": replace(current, removed=True),
            "private": replace(current, public=False),
            "suspended_uncertain": replace(current, decision=Decision.UNCERTAIN),
            "suspended_rejected": replace(current, decision=Decision.REJECTED),
        }
        for response_name, updated in updated_responses.items():
            with self.subTest(response=response_name):
                rendered = render_editorial_sample([(updated, record)])
                self.assertIn("Não há filmes aprovados no momento.", rendered)
                self.assertNotIn("<a", rendered)
                self.assertNotIn("<button", rendered)
                self.assertNotIn("https://", rendered)
                resolution = resolve_playback(updated)
                self.assertFalse(resolution.catalog_visible)
                self.assertEqual(resolution.action, PlaybackAction.NOT_LISTED)
                self.assertIsNone(resolution.official_url)
                self.assertIsNone(resolution.player_video_id)
                self.assertFalse(resolution.requires_user_action)

    def test_editorial_sample_keeps_only_official_link_when_public_embed_is_blocked(self) -> None:
        current = replace(
            self.editorial_candidate(),
            playback=PlaybackInfo(status=PlaybackStatus.EMBEDDING_BLOCKED),
        )

        resolution = resolve_playback(current)
        rendered = render_editorial_sample(
            [(current, self.editorial_record())]
        )

        self.assertTrue(resolution.catalog_visible)
        self.assertEqual(resolution.action, PlaybackAction.OPEN_OFFICIAL)
        self.assertEqual(
            resolution.official_url,
            f"https://www.youtube.com/watch?v={FAKE_EDITORIAL_VIDEO_ID}",
        )
        self.assertIsNone(resolution.player_video_id)
        self.assertTrue(resolution.requires_user_action)
        inspector = PreviewInspector()
        inspector.feed(rendered)
        official_links = [
            attrs
            for tag, attrs in inspector.tags
            if tag == "a"
        ]
        self.assertEqual(len(official_links), 1)
        self.assertEqual(
            official_links[0].get("href"),
            f"https://www.youtube.com/watch?v={FAKE_EDITORIAL_VIDEO_ID}",
        )
        self.assertIn(
            f'href="https://www.youtube.com/watch?v={FAKE_EDITORIAL_VIDEO_ID}"',
            rendered,
        )
        self.assertIn('data-official-youtube-link', rendered)
        for forbidden in ("data-simulated-player", "<iframe", "<video", "<audio"):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, rendered.lower())

    def test_editorial_sample_fails_closed_when_snapshot_identity_or_video_url_is_missing(self) -> None:
        current = self.editorial_candidate()
        correct_record = self.editorial_record()
        mismatched_record = {
            **correct_record,
            "youtube_id": "FakeID00002",
            "sources": [
                "https://example.invalid/editorial-source",
                "https://www.youtube.com/watch?v=FakeID00002",
            ],
        }
        missing_url_record = {
            **correct_record,
            "sources": ["https://example.invalid/editorial-source"],
        }

        for response_name, record in (
            ("identity_mismatch", mismatched_record),
            ("video_url_absent", missing_url_record),
        ):
            with self.subTest(response=response_name):
                rendered = render_editorial_sample([(current, record)])
                self.assertIn("identidade do vídeo não foi confirmada", rendered.lower())
                for forbidden in (
                    "data-official-youtube-link",
                    "https://www.youtube.com/watch",
                    "data-simulated-player",
                    "<iframe",
                    "<video",
                    "<audio",
                    "src=",
                    "srcset=",
                    "preload=",
                    "autoplay",
                    "<button",
                    "fetch(",
                    "xmlhttprequest",
                    "window.open(",
                    "location.href",
                ):
                    with self.subTest(forbidden=forbidden):
                        self.assertNotIn(forbidden, rendered.lower())

    def test_single_view_shows_only_four_eligible_fixture_cards(self) -> None:
        html = render_private_preview()
        inspector = PreviewInspector()
        inspector.feed(html)

        cards = [
            attrs
            for tag, attrs in inspector.tags
            if tag == "article" and "film-card" in (attrs.get("class") or "")
        ]
        self.assertEqual(len(cards), 4)
        self.assertIn("fixture-film-embed", html)
        self.assertIn("fixture-film-embed-blocked", html)
        self.assertIn("fixture-film-region-blocked", html)
        self.assertIn("fixture-film-payment", html)
        self.assertNotIn("fixture-film-removed", html)
        self.assertIn("removido", html.lower())

    def test_view_exposes_fallback_urls_as_offline_copyable_text(self) -> None:
        html = render_private_preview()

        self.assertIn("Link oficial de exemplo", html)
        self.assertIn("readonly", html)
        self.assertIn("https://www.youtube.com/watch?v=fixture-film-region-blocked", html)
        self.assertIn("navegação externa desativada", html.lower())
        self.assertNotIn(
            'href="https://www.youtube.com/watch?v=fixture-film-region-blocked"',
            html,
        )

    def test_editorial_sample_is_opt_in_and_keeps_default_fictional_catalog(self) -> None:
        html = render_private_preview()
        inspector = PreviewInspector()
        inspector.feed(html)
        controls = [
            attrs
            for tag, attrs in inspector.tags
            if tag == "button" and "data-editorial-demo-toggle" in attrs
        ]
        section = next(
            attrs
            for tag, attrs in inspector.tags
            if tag == "section" and attrs.get("id") == "amostra-editorial-piloto"
        )
        fictional_cards = [
            attrs
            for tag, attrs in inspector.tags
            if tag == "article" and "film-card" in (attrs.get("class") or "")
        ]
        editorial_cards = [
            attrs
            for tag, attrs in inspector.tags
            if tag == "article" and "editorial-card" in (attrs.get("class") or "")
        ]

        self.assertEqual(len(controls), 1)
        self.assertEqual(controls[0].get("aria-expanded"), "false")
        self.assertEqual(controls[0].get("aria-controls"), "amostra-editorial-piloto")
        self.assertIsNone(section.get("hidden"))
        self.assertEqual(len(fictional_cards), 4)
        self.assertEqual(len(editorial_cards), 4)
        self.assertIn("exemplos fictícios", html.lower())
        self.assertIn("amostra editorial oficial do piloto", html.lower())
        self.assertIn("Filtro offline: 4 títulos aceitos", html)
        self.assertIn("editorialToggle.setAttribute", html)
        self.assertIn("editorialPanel.hidden = isExpanded", html)
        self.assertIn(".editorial-sample > h2:focus", html)
        self.assertIn("Stalker", html)
        self.assertIn("White Tiger", html)
        self.assertIn("Sintel", html)
        self.assertIn("Spring", html)
        self.assertNotIn("qa-capture-panel", html)
        self.assertNotIn("FakeID00001", html)
        self.assertNotIn("First Steps", html)
        self.assertNotIn("MF1qEhBSfq4", html)

    def test_editorial_sample_offers_explicit_video_link_and_copyable_sources(self) -> None:
        html = render_private_preview()
        inspector = PreviewInspector()
        inspector.feed(html)

        video_links = [
            attrs
            for tag, attrs in inspector.tags
            if tag == "a" and "data-official-youtube-link" in attrs
        ]
        self.assertEqual(len(video_links), 4)
        self.assertIn("Abrir no YouTube", html)
        self.assertIn("Fonte editorial", html)
        self.assertIn(
            "https://www.youtube.com/watch?v=UPerb922QGM",
            html,
        )
        self.assertIn("https://www.mosfilm.ru/cinema/films/stalker/", html)
        self.assertIn("readonly", html)
        self.assertNotIn('href="https://studio.blender.org', html)

    def test_opt_in_and_catalog_actions_are_native_keyboard_controls_with_visible_focus(self) -> None:
        html = render_private_preview()
        inspector = PreviewInspector()
        inspector.feed(html)
        buttons = [
            attrs
            for tag, attrs in inspector.tags
            if tag == "button"
        ]
        toggle = next(
            attrs for attrs in buttons if "data-editorial-demo-toggle" in attrs
        )
        playback_actions = [
            attrs for attrs in buttons if "data-playback-action" in attrs
        ]

        self.assertEqual(toggle.get("type"), "button")
        self.assertEqual(toggle.get("aria-expanded"), "false")
        self.assertEqual(toggle.get("aria-controls"), "amostra-editorial-piloto")
        self.assertEqual(len(playback_actions), 4)
        for action in playback_actions:
            with self.subTest(action=action.get("data-playback-action")):
                self.assertEqual(action.get("type"), "button")
                self.assertEqual(action.get("aria-expanded"), "false")
                self.assertTrue(action.get("aria-controls"))

        self.assertIn("button:focus-visible", html)
        self.assertIn("a:focus-visible", html)
        self.assertIn("outline: 3px solid #9a5b00", html)
        self.assertIn("outline-offset: 3px", html)
        self.assertIn('tabindex="-1"', html)
        self.assertIn('if (!isExpanded) {\n        editorialPanel.querySelector("h2").focus();', html)
        for tag, attrs in inspector.tags:
            if tag == "a" and "official-watch-link" in (attrs.get("class") or ""):
                self.assertNotEqual(attrs.get("tabindex"), "-1")
                self.assertTrue(attrs.get("href"))
        self.assertIn("editorialToggle.setAttribute", html)
        self.assertIn("editorialPanel.hidden = isExpanded", html)

    def test_editorial_opt_in_is_passive_and_negative_control_stays_excluded(self) -> None:
        html = render_private_preview()
        inspector = PreviewInspector()
        inspector.feed(html)
        panel_start = html.index('id="amostra-editorial-piloto"')
        panel_end = html.index("</section>", panel_start)
        editorial_panel = html[panel_start:panel_end]
        panel_attrs = next(
            attrs
            for tag, attrs in inspector.tags
            if tag == "section" and attrs.get("id") == "amostra-editorial-piloto"
        )

        self.assertIn('class="editorial-sample"', html)
        self.assertIn("hidden", panel_attrs)
        self.assertEqual(
            sum(
                1
                for tag, attrs in inspector.tags
                if tag == "article" and "editorial-card" in (attrs.get("class") or "")
            ),
            4,
        )
        self.assertNotIn("MF1qEhBSfq4", html)
        for forbidden in (
            "data-simulated-player",
            "data-playback-action",
            "<iframe",
            "<video",
            "<audio",
            " src=",
            " poster=",
            " autoplay",
            " preload=",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, editorial_panel.lower())

        # The opt-in only changes the disclosure state; it does not rebuild or
        # augment the already-filtered sample when opened and closed repeatedly.
        toggle_script = html[html.index('const editorialToggle ='):html.index(
            'document.querySelectorAll("[data-playback-action]")'
        )]
        self.assertIn("editorialPanel.hidden = isExpanded", toggle_script)
        self.assertIn('String(!isExpanded)', toggle_script)
        self.assertIn('editorialPanel.querySelector("h2").focus()', toggle_script)
        for forbidden in ("innerHTML", "replaceChildren", "append(", "remove("):
            with self.subTest(toggle_mutation=forbidden):
                self.assertNotIn(forbidden, toggle_script)

    def test_offline_interceptor_captures_only_validated_official_destinations(self) -> None:
        html = render_private_preview()
        inspector = PreviewInspector()
        inspector.feed(html)
        links = [
            attrs
            for tag, attrs in inspector.tags
            if tag == "a" and "official-watch-link" in (attrs.get("class") or "")
        ]

        expected_ids = {
            "UPerb922QGM",
            "soRIjIJAUfA",
            "eRsGyueVLvQ",
            "WhWc3b3KhnY",
        }
        self.assertEqual(len(links), 4)
        self.assertEqual(
            {attrs["data-video-id"] for attrs in links},
            expected_ids,
        )
        interceptor = NavigationInterceptor()
        for attrs in links:
            video_id = attrs["data-video-id"]
            interceptor.intercept_user_activation(attrs)
            self.assertEqual(
                attrs["href"],
                f"https://www.youtube.com/watch?v={video_id}",
            )
            self.assertEqual(attrs.get("target"), "_blank")
            self.assertEqual(
                set((attrs.get("rel") or "").split()),
                {"noopener", "noreferrer"},
            )
            self.assertEqual(attrs.get("referrerpolicy"), "no-referrer")
            self.assertIn("no YouTube", attrs.get("aria-label") or "")
        self.assertEqual(
            set(interceptor.destinations),
            {f"https://www.youtube.com/watch?v={video_id}" for video_id in expected_ids},
        )
        self.assertNotIn("MF1qEhBSfq4", html)
        self.assertNotIn("window.open(", html)
        self.assertNotIn("location.href =", html)

    def test_official_watch_url_rejects_unvalidated_ids(self) -> None:
        for video_id in (
            "",
            "too-short",
            "fixture-film-embed",
            "MF1qEhBSfq4&list=attacker",
            "UPerb922QGM\n",
        ):
            with self.subTest(video_id=video_id):
                with self.assertRaises(ValueError):
                    build_official_watch_url(video_id)

    def test_view_has_explicit_actions_keyboard_and_mobile_support(self) -> None:
        html = render_private_preview()

        self.assertIn('<meta name="viewport" content="width=device-width, initial-scale=1">', html)
        self.assertIn('class="skip-link"', html)
        self.assertIn('type="button"', html)
        self.assertIn("aria-live=\"polite\"", html)
        self.assertIn("aria-expanded", html)
        self.assertIn(":focus-visible", html)
        self.assertIn("min-height: 48px", html)
        self.assertIn("@media (min-width: 680px)", html)
        self.assertIn("@media (prefers-reduced-motion: reduce)", html)
        self.assertIn("data-editorial-demo-toggle", html)
        self.assertIn('aria-controls="amostra-editorial-piloto"', html)
        self.assertIn("aria-expanded", html)

    def test_view_never_loads_media_iframe_or_external_assets(self) -> None:
        html = render_private_preview().lower()

        for forbidden in (
            "<iframe",
            "<video",
            "<audio",
            "<img",
            "<script src=",
            "<link rel=",
            "fetch(",
            "xmlhttprequest",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, html)


if __name__ == "__main__":
    unittest.main()
