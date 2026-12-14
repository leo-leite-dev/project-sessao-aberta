import json
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from sessao_aberta.catalog import (
    Candidate,
    Decision,
    UploadKind,
    catalog_items,
)


FIXTURE = Path(__file__).parents[1] / "fixtures" / "pilot-editorial-sample.json"
DEFAULT_FIXTURE = Path(__file__).parents[1] / "fixtures" / "catalog-samples.json"


def load_pilot_candidates() -> tuple[dict, list[Candidate]]:
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    candidates = []
    for item in data["approved"]:
        candidates.append(
            Candidate(
                id=item["youtube_id"],
                title=item["title"],
                decision=Decision.APPROVED,
                reason="amostra editorial confirmada no piloto autorizado",
                complete=True,
                authorized_source=True,
                upload_kind=UploadKind.COMMON_VIDEO,
                public=True,
                removed=False,
            )
        )

    item = data["control_negative"]
    candidates.append(
        Candidate(
            id=item["youtube_id"],
            title=item["title"],
            decision=Decision.REJECTED,
            reason="tutorial de controle negativo",
            complete=False,
            authorized_source=True,
            upload_kind=UploadKind.COMMON_VIDEO,
            public=True,
            removed=False,
        )
    )
    return data, candidates


class PilotEditorialSampleTests(unittest.TestCase):
    def test_catalog_selection_keeps_four_pilot_titles_and_rejects_tutorial(self) -> None:
        data, candidates = load_pilot_candidates()

        self.assertIn("não fictícia", data["_notice"].lower())
        self.assertIn("não substitui aprovação pública", data["_notice"].lower())
        self.assertEqual(
            {item.id for item in catalog_items(candidates)},
            {
                "UPerb922QGM",
                "soRIjIJAUfA",
                "eRsGyueVLvQ",
                "WhWc3b3KhnY",
            },
        )
        self.assertEqual(data["control_negative"]["youtube_id"], "MF1qEhBSfq4")
        self.assertNotIn(
            data["control_negative"]["youtube_id"],
            {item.id for item in catalog_items(candidates)},
        )

    def test_every_fixture_id_and_source_is_from_the_authorized_roadmap_sample(self) -> None:
        data, _ = load_pilot_candidates()
        records = [*data["approved"], data["control_negative"]]
        expected_sources = {
            "UPerb922QGM": {
                "https://www.mosfilm.ru/cinema/films/stalker/",
                "https://www.youtube.com/watch?v=UPerb922QGM",
            },
            "soRIjIJAUfA": {
                "https://mosfilm.ru/about/news/mosfilm-zapustil-angloyazychnyy-kanal-v-youtube/",
                "https://www.youtube.com/watch?v=soRIjIJAUfA",
            },
            "eRsGyueVLvQ": {
                "https://studio.blender.org/projects/sintel/",
                "https://www.youtube.com/watch?v=eRsGyueVLvQ",
            },
            "WhWc3b3KhnY": {
                "https://studio.blender.org/projects/spring/pages/about/",
                "https://www.youtube.com/watch?v=WhWc3b3KhnY",
            },
            "MF1qEhBSfq4": {
                "https://studio.blender.org/training/blender-2-8-fundamentals/first-steps/",
                "https://www.youtube.com/watch?v=MF1qEhBSfq4",
            },
        }
        self.assertEqual(
            {record["youtube_id"] for record in records},
            set(expected_sources),
        )
        for record in records:
            with self.subTest(youtube_id=record["youtube_id"]):
                self.assertEqual(set(record["sources"]), expected_sources[record["youtube_id"]])
                video_urls = [
                    url for url in record["sources"] if urlparse(url).netloc == "www.youtube.com"
                ]
                self.assertEqual(len(video_urls), 1)
                self.assertEqual(
                    parse_qs(urlparse(video_urls[0]).query)["v"][0],
                    record["youtube_id"],
                )

    def test_default_fixture_remains_the_separate_synthetic_sample(self) -> None:
        pilot_data = json.loads(FIXTURE.read_text(encoding="utf-8"))
        default_data = json.loads(DEFAULT_FIXTURE.read_text(encoding="utf-8"))

        self.assertNotEqual(FIXTURE, DEFAULT_FIXTURE)
        self.assertIn("inventados", default_data["_notice"])
        self.assertIn("não fictícia", pilot_data["_notice"].lower())


if __name__ == "__main__":
    unittest.main()
