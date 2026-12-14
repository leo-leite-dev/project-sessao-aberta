import unittest
from html.parser import HTMLParser

from sessao_aberta.private_demo import load_demo_films, render_private_demo


class DemoInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tags: list[tuple[str, dict[str, str | None]]] = []

    def handle_starttag(self, tag, attrs) -> None:
        self.tags.append((tag, dict(attrs)))


class PrivateDemoTests(unittest.TestCase):
    def test_fixture_has_candidate_negative_duplicate_uncertain_approved_and_suspended(self) -> None:
        films = load_demo_films()
        by_status: dict[str, list[dict[str, object]]] = {}
        for film in films:
            by_status.setdefault(str(film["workflow_status"]), []).append(film)

        self.assertTrue(by_status["discovered"])
        self.assertTrue(by_status["review"])
        self.assertTrue(by_status["approved"])
        self.assertTrue(by_status["rejected"])
        self.assertTrue(by_status["suspended"])
        duplicate = next(film for film in films if film["id"] == "fake-candidate-duplicate-001")
        self.assertEqual(duplicate["work_key"], "salt-letters")
        self.assertEqual(duplicate["duplicate_of"], "fake-candidate-001")
        self.assertTrue(
            all(
                "UPerb922QGM" not in str(film)
                and "MF1qEhBSfq4" not in str(film)
                for film in films
            )
        )

    def test_single_html_contains_discovery_review_catalog_detail_and_simulations(self) -> None:
        html = render_private_demo()
        for text in (
            "Vitrine curada",
            "Curadoria",
            "Revisar antes de publicar",
            "Importar amostra fictícia local",
            "Buscar no catálogo",
            "Gênero",
            "Década",
            "Duração",
            "Idioma confirmado",
            "Ficha editorial fictícia",
            "Simular assistir",
            "Suspender esta ficha",
        ):
            with self.subTest(text=text):
                self.assertIn(text, html)
        self.assertIn("data-view-tab", html)
        self.assertIn("fake-candidate-001", html)
        self.assertIn("fake-candidate-duplicate-001", html)
        self.assertIn("normalize(\"NFD\")", html)
        self.assertIn("workflow_status === \"approved\"", html)
        self.assertIn("Nenhum filme corresponde a esta busca", html)
        self.assertIn("Falha de reprodução simulada", html)
        self.assertIn("Aprovar filme completo", html)
        self.assertIn("Suspender", html)
        self.assertNotIn("UPerb922QGM", html)

    def test_page_is_self_contained_and_has_no_external_navigation_or_media(self) -> None:
        html = render_private_demo()
        inspector = DemoInspector()
        inspector.feed(html)
        anchors = [attrs for tag, attrs in inspector.tags if tag == "a"]
        self.assertEqual([attrs.get("href") for attrs in anchors], ["#conteudo"])
        self.assertIn("default-src 'none'", html)
        self.assertIn("connect-src 'none'", html)
        self.assertIn("form-action 'none'", html)
        self.assertNotIn("<script src=", html.lower())
        self.assertNotIn("fetch(", html.lower())
        self.assertNotIn("window.open(", html.lower())
        for tag, attrs in inspector.tags:
            with self.subTest(tag=tag):
                self.assertNotIn(
                    tag,
                    {"iframe", "video", "audio", "img", "source", "object", "embed", "link"},
                )
                self.assertNotIn("src", attrs)
                self.assertNotIn("srcset", attrs)


if __name__ == "__main__":
    unittest.main()
