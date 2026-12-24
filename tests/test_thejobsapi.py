import unittest
from unittest.mock import Mock, patch

import main
from job_sources import thejobsapi

JOB = {
    "title": "Developer", "organization": "Example", "url": "https://example.invalid/jobs/1",
    "locations": [{"country": "US", "label": "Austin, TX"}],
    "employment_types": ["PART_TIME"], "work_arrangement": "on_site",
}


def page(rows, cursor=None):
    return Mock(status_code=200, json=lambda: {"jobs": rows, "next_cursor": cursor})


class JobsApiTests(unittest.TestCase):
    @patch("job_sources.thejobsapi.requests.get")
    def test_preview_keeps_profile_and_key_local_and_stops_repeated_cursor(self, get):
        get.side_effect = [page([], "next"), page([JOB, {}, None, dict(JOB, country="CA")], "next")]
        [job] = thejobsapi.fetch_jobs("Private title", sample=True, api_key="ignored")
        self.assertEqual((job["work_mode"], job["job_type"]), ("on-site", "part-time"))
        self.assertEqual(get.call_count, 2)
        self.assertTrue(get.call_args.args[0].endswith("/demo/jobs"))
        self.assertEqual(get.call_args.kwargs["headers"], {})
        self.assertEqual(get.call_args.kwargs["params"], {"limit": 100, "cursor": "next"})

    @patch("job_sources.thejobsapi.requests.get")
    def test_account_needs_key_and_limits_requests(self, get):
        with self.assertRaises(ValueError):
            thejobsapi.fetch_jobs("Developer", sample=False)
        get.return_value = page([JOB] * 35, "more")
        jobs = thejobsapi.fetch_jobs("Developer", sample=False, api_key="test")
        self.assertEqual(len(jobs), 30)
        get.assert_called_once()
        self.assertEqual(get.call_args.kwargs["headers"], {"Authorization": "Bearer test"})
        self.assertEqual(get.call_args.kwargs["params"]["title"], "Developer")

    @patch("job_sources.thejobsapi.requests.get")
    def test_error_does_not_echo_key(self, get):
        get.return_value = Mock(status_code=429, text="private")
        with self.assertRaisesRegex(ValueError, "HTTP 429") as error:
            thejobsapi.fetch_jobs("Developer", sample=False, api_key="private")
        self.assertNotIn("private", str(error.exception))

    @patch("builtins.print")
    @patch("main.write_jobs_to_docx")
    @patch("main.fetch_all_jobs")
    @patch("job_sources.thejobsapi.requests.get", return_value=page([JOB]))
    def test_preview_skips_configured_sources_and_document(self, get, other, write, output):
        main.main(["--thejobsapi", "sample"])
        other.assert_not_called()
        write.assert_not_called()
