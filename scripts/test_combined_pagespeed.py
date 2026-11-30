import asyncio
import io
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from openpyxl import load_workbook
from job_gate import ActiveUserGate
from tabs.google_speed.integration import PageSpeedOptions
from tabs.google_speed.jobs import GoogleSpeedJob
from tabs.seo_checker.config import CheckOptions, RuntimeOptions
from tabs.seo_checker.jobs import Job, JobManager
from tabs.seo_checker.exporters import rows_to_xlsx_bytes


def options(strategies=None, categories=None, concurrency=2):
    return PageSpeedOptions.from_payload({'strategies': strategies or ['mobile', 'desktop'],
        'categories': categories or ['performance', 'accessibility', 'best-practices', 'seo'],
        'api_key': 'private-test-key', 'concurrency': concurrency})


async def seo(url, *_args, **_kwargs):
    return {'URL': url, 'Title': 'Title for ' + url, 'Кол-во H1': '1'}


class CombinedTests(unittest.TestCase):
    def job(self, speed=None, urls=None):
        return Job(urls or ['https://first.example', 'https://second.example'], CheckOptions(), RuntimeOptions(), 'test', pagespeed=speed)

    def test_combined_results_match_domains_and_xlsx_keeps_numeric_scores(self):
        job = self.job(options())
        def speed(_self, url, strategy):
            value = (10 if 'first' in url else 60) + (1 if strategy == 'mobile' else 2)
            return {'status': 'success', 'scores': {'performance': value, 'accessibility': 0, 'best-practices': 90, 'seo': 100}}
        with patch('tabs.seo_checker.jobs.checks.run_all_checks', side_effect=seo), patch.object(GoogleSpeedJob, '_check_url_with_retries', speed):
            asyncio.run(job._run_async())
        self.assertEqual((job.completed, job.total, job.seo_completed, job.pagespeed_completed), (6, 6, 2, 4))
        manager = JobManager(ActiveUserGate())
        manager._jobs[job.id] = job
        rows = manager.results(job.id)
        self.assertEqual([row['PSI Mobile Performance'] for row in rows], [11, 61])
        self.assertEqual([row['PSI Desktop Performance'] for row in rows], [12, 62])
        workbook = load_workbook(io.BytesIO(rows_to_xlsx_bytes(rows)), data_only=True)
        values = list(workbook.active.values)
        self.assertEqual(len(values), 3)
        headers = list(values[0])
        self.assertEqual(values[1][headers.index('PSI Mobile Accessibility')], 0)
        self.assertEqual(values[2][headers.index('PSI Desktop Performance')], 62)
        self.assertNotIn('private-test-key', str(values))

    def test_column_order_and_image_formats_keep_pagespeed_scores(self):
        from tabs.seo_checker.checkers.seo.images import IMAGE_FORMATS
        job = self.job(options(['mobile'], ['seo']), ['example.com'])
        job.check_options.column_order = ['check_titles', 'check_status_codes']
        job.check_options.check_image_formats = True
        image_format = IMAGE_FORMATS[0]
        job.results = [(0, {'URL': 'example.com', 'Title': 'A title', 'Код ответа': '200',
                           f'{image_format}: количество': '1',
                           f'{image_format}: ссылки на изображения': 'https://example.com/image',
                           'PSI Mobile SEO': 99, 'PSI Mobile Status': 'success', 'PSI Mobile Error': ''})]
        manager = JobManager(ActiveUserGate())
        manager._jobs[job.id] = job
        row = manager.results(job.id)[0]
        self.assertLess(list(row).index('Title'), list(row).index('Код ответа'))
        self.assertEqual(row[f'{image_format}: количество'], '1')
        self.assertEqual(row['PSI Mobile SEO'], 99)

    def test_seo_only_does_not_call_pagespeed(self):
        job = self.job()
        with patch('tabs.seo_checker.jobs.checks.run_all_checks', side_effect=seo), patch.object(GoogleSpeedJob, '_check_url_with_retries') as request:
            asyncio.run(job._run_async())
        request.assert_not_called()
        self.assertEqual(job.completed, 2)
        self.assertNotIn('PSI Mobile Performance', job.results[0][1])

    def test_selected_strategy_and_category_only(self):
        job = self.job(options(['desktop'], ['seo']), ['example.com'])
        with patch('tabs.seo_checker.jobs.checks.run_all_checks', side_effect=seo), patch.object(GoogleSpeedJob, '_check_url_with_retries', return_value={'status': 'success', 'scores': {'seo': 97}}) as request:
            asyncio.run(job._run_async())
        request.assert_called_once_with('https://example.com', 'desktop')
        row = job.results[0][1]
        self.assertEqual(row['PSI Desktop SEO'], 97)
        self.assertNotIn('PSI Mobile SEO', row)
        self.assertNotIn('PSI Desktop Performance', row)

    def test_api_errors_preserve_seo_and_do_not_become_zero(self):
        job = self.job(options(['mobile'], ['performance']), ['example.com'])
        with patch('tabs.seo_checker.jobs.checks.run_all_checks', side_effect=seo), patch.object(GoogleSpeedJob, '_check_url_with_retries', return_value={'status': 'error', 'error': 'quota for private-test-key', 'scores': {}}):
            asyncio.run(job._run_async())
        row = job.results[0][1]
        self.assertEqual(row['Title'], 'Title for example.com')
        self.assertIsNone(row['PSI Mobile Performance'])
        self.assertEqual(row['PSI Mobile Status'], 'error')
        self.assertNotIn('private-test-key', row['PSI Mobile Error'])
        self.assertEqual(job.pagespeed_errors, 1)

    def test_stop_prevents_new_pagespeed_requests(self):
        job = self.job(options(concurrency=1), ['example.com'])
        def stop(*_args):
            job.cancel()
            return {'status': 'success', 'scores': {'performance': 75}}
        with patch('tabs.seo_checker.jobs.checks.run_all_checks', side_effect=seo), patch.object(GoogleSpeedJob, '_check_url_with_retries', side_effect=stop) as request:
            asyncio.run(job._run_async())
        self.assertEqual(request.call_count, 1)
        self.assertTrue(job.is_cancelled())
        self.assertEqual(job.pagespeed_completed, 1)

    def test_queued_stop_becomes_terminal(self):
        manager = JobManager(ActiveUserGate())
        job = self.job(options())
        manager._jobs[job.id] = job
        manager._queue.append(job.id)
        self.assertTrue(manager.stop(job.id))
        self.assertEqual(job.status, 'stopped')
        self.assertEqual(manager.status_snapshot(job)['pagespeed_total'], 4)

    def test_invalid_key_or_categories_rejected_before_start(self):
        from app import app, job_manager
        client = app.test_client()
        with patch.object(job_manager, 'create_job') as create:
            for payload in [{'strategies': ['mobile'], 'categories': ['seo']}, {'strategies': ['mobile'], 'categories': [], 'api_key': 'test'}]:
                result = client.post('/api/job', json={'urls': 'example.com', 'pagespeed': payload})
                self.assertEqual(result.status_code, 400)
            create.assert_not_called()
        self.assertIsNone(PageSpeedOptions.from_payload({'strategies': [], 'categories': []}))

    def test_ui_keeps_both_tabs_and_unique_ids(self):
        from app import app
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(app.test_client().get('/').data, 'html.parser')
        ids = [node['id'] for node in soup.select('[id]')]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(soup.select('#seo-pagespeed-settings input[type=checkbox]')), 6)
        self.assertIsNotNone(soup.select_one('#gs-urls'))
        self.assertIsNotNone(soup.select_one('#gs-start-btn'))


if __name__ == '__main__':
    unittest.main()
