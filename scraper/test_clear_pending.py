import unittest
from unittest.mock import MagicMock, patch

from .clear_pending import main


class ClearPendingTests(unittest.TestCase):
    @patch("scraper.clear_pending.scrape_source", return_value=0)
    @patch("scraper.clear_pending.SupabaseRest")
    def test_selects_at_most_2000_pending_records_across_sources_and_methods(
        self, supabase_factory, scrape_source
    ):
        supabase = MagicMock()
        supabase_factory.return_value = supabase
        records = [
            {
                "id": str(index),
                "source": "people" if index % 2 == 0 else "gmw",
                "discovered_url": f"https://example.com/{index}",
                "discovery_method": "rss" if index % 3 == 0 else "sitemap",
            }
            for index in range(2100)
        ]

        def fetch(_method, _table, *, params):
            start = int(params["offset"])
            limit = int(params["limit"])
            self.assertEqual(params["processing_status"], "eq.pending")
            self.assertNotIn("source", params)
            self.assertNotIn("discovery_method", params)
            return records[start : start + limit]

        supabase.request.side_effect = fetch

        self.assertEqual(main(), 0)
        self.assertEqual(supabase.request.call_count, 4)
        self.assertEqual(
            sum(len(call.args[1]) for call in scrape_source.call_args_list), 2000
        )
        self.assertEqual(
            {call.args[0] for call in scrape_source.call_args_list}, {"people", "gmw"}
        )
        self.assertEqual(
            scrape_source.call_args_list[0].args[1][0]["discovery_method"], "rss"
        )
        supabase.session.close.assert_called_once()

    @patch("scraper.clear_pending.scrape_source", return_value=0)
    @patch("scraper.clear_pending.SupabaseRest")
    def test_reports_unsupported_sources_and_still_processes_supported_records(
        self, supabase_factory, scrape_source
    ):
        supabase = MagicMock()
        supabase_factory.return_value = supabase
        supabase.request.side_effect = [
            [{"source": "unknown"}, {"source": "bjnews"}],
            [],
        ]

        self.assertEqual(main(), 1)
        self.assertEqual(scrape_source.call_args.args[:2], ("bjnews", [{"source": "bjnews"}]))

    @patch("scraper.clear_pending.SupabaseRest")
    def test_reports_selection_errors(self, supabase_factory):
        supabase = MagicMock()
        supabase_factory.return_value = supabase
        supabase.request.side_effect = RuntimeError("database unavailable")

        self.assertEqual(main(), 1)
        supabase.session.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
