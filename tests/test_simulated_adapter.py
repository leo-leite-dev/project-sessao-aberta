import unittest

from sessao_aberta.simulated_adapter import (
    AdapterTimeout,
    InvalidResponse,
    QuotaExhausted,
    Scenario,
    SimulatedCandidate,
    SimulatedCandidateAdapter,
)


class SimulatedAdapterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.fixture = [
            SimulatedCandidate("fake-a", "Canal fictício"),
            SimulatedCandidate("fake-a", "Canal duplicado"),
            SimulatedCandidate("fake-b", "Canal fictício"),
            SimulatedCandidate("fake-gone", "Canal fictício", removed=True),
            SimulatedCandidate("fake-private", "Canal fictício", public=False),
        ]

    def test_deduplicates_and_excludes_removed_items(self) -> None:
        page = SimulatedCandidateAdapter(self.fixture).list_candidates()
        self.assertEqual([item.video_id for item in page.items], ["fake-a", "fake-b"])
        self.assertIsNone(page.next_page_token)

    def test_limits_page_and_page_size_without_region_requirement(self) -> None:
        adapter = SimulatedCandidateAdapter(self.fixture, max_pages=2, max_page_size=2)
        with self.assertRaises(ValueError):
            adapter.list_candidates(page=3)
        with self.assertRaises(ValueError):
            adapter.list_candidates(page_size=3)

    def test_returns_a_bounded_next_page_token(self) -> None:
        adapter = SimulatedCandidateAdapter(self.fixture, max_pages=2)
        page = adapter.list_candidates(page_size=1)
        self.assertEqual(page.next_page_token, "2")
        final_page = adapter.list_candidates(page=2, page_size=1)
        self.assertIsNone(final_page.next_page_token)

    def test_simulates_operational_failures(self) -> None:
        expected = {
            Scenario.QUOTA_EXHAUSTED: QuotaExhausted,
            Scenario.TIMEOUT: AdapterTimeout,
            Scenario.INVALID_RESPONSE: InvalidResponse,
        }
        for scenario, error in expected.items():
            with self.subTest(scenario=scenario):
                adapter = SimulatedCandidateAdapter(self.fixture, scenario)
                with self.assertRaises(error):
                    adapter.list_candidates()


if __name__ == "__main__":
    unittest.main()
