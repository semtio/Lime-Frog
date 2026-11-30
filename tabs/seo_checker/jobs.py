import asyncio
import logging
import threading
import time
import uuid
from typing import Dict, List, Optional, Tuple

import httpx

from . import checks
from .config import CheckOptions, RuntimeOptions
from tabs.google_speed.integration import PageSpeedOptions
from .network.link_cache import LinkCheckCache
from job_gate import ActiveUserGate

# Импорт из корневого модуля (два уровня вверх)
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))
from logging_config import create_job_logger, cleanup_job_logger, mask_sensitive_url


class Job:
    def __init__(
        self,
        urls: List[str],
        check_options: CheckOptions,
        runtime: RuntimeOptions,
        owner_session: str,
        on_complete_callback=None,
        pagespeed: Optional[PageSpeedOptions] = None,
    ):
        self.id = uuid.uuid4().hex
        self.urls = urls
        self.check_options = check_options
        self.runtime = runtime
        self.owner_session = owner_session
        self.status: str = "queued"  # Изменено с "pending" на "queued"
        self.created_at = time.time()
        self.results: List[tuple[int, Dict[str, str]]] = []
        self.error: Optional[str] = None
        self.pagespeed = pagespeed
        self.url_total = len(urls)
        self.seo_completed = 0
        self.pagespeed_completed = 0
        self.pagespeed_errors = 0
        self.total = len(urls) * (1 + (len(pagespeed.strategies) if pagespeed else 0))
        self.completed = 0
        self.queue_position: int = 0  # Позиция в очереди
        self._lock = threading.Lock()
        self._cancel = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._on_complete = on_complete_callback
        self.pagespeed_runner = pagespeed.runner(self._cancel) if pagespeed else None

    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def cancel(self):
        self._cancel.set()

    def is_cancelled(self) -> bool:
        return self._cancel.is_set()

    def _run(self):
        # Создать job-specific logger
        job_logger = create_job_logger(self.id)

        # Логируем старт job с параметрами
        enabled_checks = [k for k, v in self.check_options.to_dict().items() if v]
        job_logger.info(f"Job started: {self.url_total} URLs")
        job_logger.info(
            f"Runtime options: timeout={self.runtime.timeout_seconds}s, retries={self.runtime.retries}, concurrency={self.runtime.concurrency}"
        )
        job_logger.info(
            f"Enabled checks ({len(enabled_checks)}): {', '.join(enabled_checks)}"
        )

        start_time = time.time()
        self.status = "running"

        try:
            asyncio.run(self._run_async())
            if self.is_cancelled():
                self.status = "stopped"
                job_logger.warning("Job stopped by user")
            elif self.error:
                self.status = "error"
                job_logger.error(f"Job failed: {self.error}")
            else:
                self.status = "completed"
                duration = time.time() - start_time
                error_count = sum(
                    1
                    for _, row in self.results
                    if "ошибка:" in row.get("Код ответа", "")
                )
                job_logger.info(
                    f"Job completed: {self.completed}/{self.total} URLs processed in {duration:.1f}s"
                )
                job_logger.info(
                    f"Summary: {self.seo_completed - error_count} SEO OK, {error_count} SEO errors; {self.pagespeed_errors} PageSpeed errors"
                )
        except Exception as exc:  # pragma: no cover - defensive
            self.error = str(exc)
            self.status = "error"
            job_logger.exception(f"Job failed with exception: {exc}")
        finally:
            # Закрыть job logger
            cleanup_job_logger(self.id)

            # Вызвать callback после завершения
            if self._on_complete:
                self._on_complete(self.id)

    async def _run_async(self):
        self._pagespeed_sem = asyncio.Semaphore(self.pagespeed.concurrency if self.pagespeed else 1)
        limits = httpx.Limits(
            max_keepalive_connections=self.runtime.concurrency,
            max_connections=self.runtime.concurrency * 2,
        )
        timeout = httpx.Timeout(self.runtime.timeout_seconds)
        async with httpx.AsyncClient(
            headers=checks.BROWSER_HEADERS, limits=limits, timeout=timeout
        ) as client:
            sem = asyncio.Semaphore(self.runtime.concurrency)
            link_cache = LinkCheckCache()
            tasks = [
                asyncio.create_task(self._process_single(idx, url, client, sem, link_cache))
                for idx, url in enumerate(self.urls)
            ]
            try:
                await asyncio.gather(*tasks)
            finally:
                await link_cache.close()

    async def _process_single(
        self, idx: int, url: str, client: httpx.AsyncClient, sem: asyncio.Semaphore,
        link_cache: Optional[LinkCheckCache] = None,
    ):
        if self.is_cancelled():
            return

        job_logger = logging.getLogger(f"lime_frog.job.{self.id}")

        async with sem:
            if self.is_cancelled():
                return

            start_time = time.time()
            try:
                row = await checks.run_all_checks(
                    url, client, self.check_options, self.runtime, link_cache=link_cache
                )
                elapsed_ms = (time.time() - start_time) * 1000

                # Логируем успешную обработку
                status_code = row.get("Код ответа", "unknown")
                final_url = row.get("Редирект", url) if row.get("Редирект") else url
                job_logger.info(
                    f"[{idx + 1}/{self.url_total}] {mask_sensitive_url(url)} → {status_code} | "
                    f"{elapsed_ms:.0f}ms | final: {mask_sensitive_url(final_url)[:50]}"
                )

            except Exception as exc:  # pragma: no cover - defensive
                elapsed_ms = (time.time() - start_time) * 1000
                error_type = type(exc).__name__

                # Логируем ошибку
                job_logger.error(
                    f"[{idx + 1}/{self.url_total}] {mask_sensitive_url(url)} → ERROR ({error_type}) | "
                    f"{elapsed_ms:.0f}ms | {str(exc)[:100]}"
                )

                row = {col: "" for col in checks.get_active_columns(self.check_options)}
                row["URL"] = url
                row["Код ответа"] = f"ошибка: {exc}"[:200]

            with self._lock:
                if self.pagespeed:
                    row.update(self.pagespeed.initial_columns())
                self.results.append((idx, row))
                self.completed += 1
                self.seo_completed += 1

        if self.pagespeed and not self.is_cancelled():
            await asyncio.gather(*(self._check_pagespeed(url, row, strategy) for strategy in self.pagespeed.strategies))

    async def _check_pagespeed(self, url, row, strategy):
        async with self._pagespeed_sem:
            if self.is_cancelled():
                return
            normalized = url if url.startswith(('http://', 'https://')) else 'https://' + url
            try:
                result = await asyncio.to_thread(self.pagespeed_runner._check_url_with_retries, normalized, strategy)
            except Exception:
                result = {'status': 'error', 'error': 'Ошибка запроса PageSpeed', 'scores': {}}
            with self._lock:
                row.update(self.pagespeed.result_columns(strategy, result))
                self.completed += 1
                self.pagespeed_completed += 1
                if result.get('status') not in ('success', 'stopped'):
                    self.pagespeed_errors += 1


class JobManager:
    def __init__(
        self,
        gate: ActiveUserGate,
        max_concurrent_jobs: int = 1,
        max_parallel_owner: int = 6,
    ):
        self._jobs: Dict[str, Job] = {}
        self._lock = threading.Lock()
        self._max_concurrent = max_concurrent_jobs
        self._queue: List[str] = []  # Очередь job_id
        self._sessions: Dict[str, float] = {}  # session_id -> last_heartbeat_time
        self._session_timeout = 10  # Таймаут сессии в секундах
        self._gate = gate
        self._max_parallel_owner = max_parallel_owner

    def create_job(
        self,
        urls: List[str],
        check_options: CheckOptions,
        runtime: RuntimeOptions,
        owner_session: str,
        pagespeed: Optional[PageSpeedOptions] = None,
    ) -> Job:
        job = Job(
            urls,
            check_options,
            runtime,
            owner_session,
            on_complete_callback=self._on_job_complete,
            pagespeed=pagespeed,
        )
        with self._lock:
            self._jobs[job.id] = job
            self._queue.append(job.id)
            self._update_queue_positions()
            self._process_queue()
        return job

    def _on_job_complete(self, job_id: str):
        """Обработчик завершения задачи - запускает следующую из очереди."""
        job = self._jobs.get(job_id)
        if job:
            self._gate.on_finish(job.owner_session)
        with self._lock:
            self._process_queue()

    def _update_queue_positions(self):
        """Обновляет позиции в очереди для всех задач."""
        for idx, job_id in enumerate(self._queue):
            job = self._jobs.get(job_id)
            if job and job.status == "queued":
                job.queue_position = idx + 1

    def _process_queue(self):
        """Запускает задачи из очереди, если есть свободные слоты."""
        running_count = sum(1 for job in self._jobs.values() if job.status == "running")
        if running_count >= self._max_concurrent:
            return

        active_owner = self._gate.active_owner()
        queued_job_ids = list(self._queue)

        if active_owner is None:
            for job_id in queued_job_ids:
                job = self._jobs.get(job_id)
                if job and job.status == "queued":
                    active_owner = job.owner_session
                    break

        if not active_owner:
            return

        for job_id in queued_job_ids:
            job = self._jobs.get(job_id)
            if not job or job.status != "queued":
                if job_id in self._queue:
                    self._queue.remove(job_id)
                continue

            if job.owner_session != active_owner:
                continue

            if running_count >= self._max_concurrent:
                break

            if not self._gate.can_start(active_owner, self._max_parallel_owner):
                break

            if job_id in self._queue:
                self._queue.remove(job_id)
            job.queue_position = 0
            self._gate.on_start(active_owner)
            job.start()
            running_count += 1

        self._update_queue_positions()

    def get(self, job_id: str) -> Optional[Job]:
        with self._lock:
            return self._jobs.get(job_id)

    def stop(self, job_id: str) -> bool:
        job = self.get(job_id)
        if not job:
            return False
        job.cancel()

        # Удалить из очереди и обработать следующую
        with self._lock:
            if job_id in self._queue:
                self._queue.remove(job_id)
                job.status = "stopped"
                job.queue_position = 0
                self._update_queue_positions()
            self._process_queue()

        return True

    def status_snapshot(self, job: Job) -> Dict:
        return {
            "id": job.id,
            "status": job.status,
            "queue_position": job.queue_position,
            "total": job.total,
            "completed": job.completed,
            "error": job.error,
            "has_results": bool(job.results),
            "url_total": job.url_total,
            "seo_completed": job.seo_completed,
            "pagespeed_completed": job.pagespeed_completed,
            "pagespeed_total": job.url_total * (len(job.pagespeed.strategies) if job.pagespeed else 0),
            "pagespeed_errors": job.pagespeed_errors,
        }

    def get_stats(self) -> Dict:
        """Возвращает статистику: количество активных пользователей и очередь."""
        with self._lock:
            # Очистить устаревшие сессии
            self._cleanup_sessions()

            active_jobs = sum(
                1 for job in self._jobs.values() if job.status in ("running", "queued")
            )
            running_jobs = sum(
                1 for job in self._jobs.values() if job.status == "running"
            )
            queued_jobs = len(self._queue)

            # Количество активных пользователей = количество активных сессий
            active_users = len(self._sessions)

            return {
                "active_users": active_users,
                "running": running_jobs,
                "queued": queued_jobs,
                "max_concurrent": self._max_concurrent,
            }

    def heartbeat(self, session_id: str):
        """Регистрирует heartbeat от активной вкладки."""
        with self._lock:
            self._sessions[session_id] = time.time()

    def _cleanup_sessions(self):
        """Удаляет устаревшие сессии."""
        current_time = time.time()
        expired = [
            sid
            for sid, last_time in self._sessions.items()
            if current_time - last_time > self._session_timeout
        ]
        for sid in expired:
            del self._sessions[sid]

    def results(self, job_id: str) -> Optional[List[Dict[str, str]]]:
        job = self.get(job_id)
        if not job:
            return None
        rows = [row for _, row in sorted(job.results, key=lambda item: item[0])]
        max_alts = max((int(key[4:]) for row in rows for key in row
                        if key.startswith("Alt-") and key[4:].isdigit()), default=0)
        columns = checks.get_active_columns(job.check_options, max_alts)
        if job.check_options.check_image_formats:
            from .checkers.seo.images import IMAGE_FORMATS

            # Keep a format's column pair only when at least one page has it.
            # Filter the whole result set so every row shares the same schema.
            empty_columns = set()
            for image_format in IMAGE_FORMATS:
                count_column = f"{image_format}: количество"
                links_column = f"{image_format}: ссылки на изображения"
                if not any(
                    str(row.get(count_column, "")).strip() not in ("", "0")
                    or str(row.get(links_column, "")).strip()
                    for row in rows
                ):
                    empty_columns.update((count_column, links_column))
            columns = [column for column in columns if column not in empty_columns]
        if job.pagespeed:
            columns.extend(job.pagespeed.initial_columns())
        return [{column: row.get(column, "") for column in columns} for row in rows]
