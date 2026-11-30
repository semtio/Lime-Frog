"""Run Lime Frog SEO checks directly, without the web app or CSV downloads."""

import argparse
import asyncio
import json
import sys
from pathlib import Path

import httpx

from tabs.seo_checker.checks import BROWSER_HEADERS, run_all_checks
from tabs.seo_checker.config import CheckOptions, RuntimeOptions


def arguments():
    parser = argparse.ArgumentParser(
        description="Проверить сайты и получить JSON прямо в консоли."
    )
    parser.add_argument("urls", nargs="*", help="URL для проверки")
    parser.add_argument("--input", type=Path, help="Текстовый файл: один URL на строку")
    parser.add_argument("--output", type=Path, help="Сохранить результат в файл вместо stdout")
    parser.add_argument("--json", action="store_true", help="Один JSON-массив вместо потокового JSONL")
    parser.add_argument("--full", action="store_true", help="Все проверки, включая sitemap, robots и CMS")
    parser.add_argument("--concurrency", type=int, default=2, help="Одновременных сайтов (1–10; по умолчанию 2)")
    parser.add_argument("--timeout", type=int, default=10, help="Таймаут каждого запроса в секундах")
    parser.add_argument("--retries", type=int, default=None, help="Повторные попытки: 0 в быстром режиме, 2 в полном")
    return parser.parse_args()


def collect_urls(args):
    urls = list(args.urls)
    if args.input:
        urls.extend(args.input.read_text(encoding="utf-8-sig").splitlines())
    return list(dict.fromkeys(
        line.strip() for line in urls if line.strip() and not line.lstrip().startswith("#")
    ))


def options(full):
    checks = CheckOptions()
    if not full:
        checks.check_sitemap = False
        checks.check_pages_from_sitemap = False
        checks.check_robots = False
        checks.check_404 = False
        checks.check_cms = False
        checks.check_html_structure = False
        checks.check_heading_duplicates = False
        checks.collect_h2 = False
        checks.collect_h3 = False
        checks.collect_h4 = False
        checks.collect_h5 = False
        checks.collect_h6 = False
    return checks


async def scan(urls, args, output):
    runtime = RuntimeOptions(
        timeout_seconds=args.timeout,
        retries=args.retries if args.retries is not None else (2 if args.full else 0),
        concurrency=args.concurrency,
    )
    checks = options(args.full)
    limits = httpx.Limits(max_connections=args.concurrency * 2)
    timeout = httpx.Timeout(args.timeout)
    semaphore = asyncio.Semaphore(args.concurrency)

    async with httpx.AsyncClient(headers=BROWSER_HEADERS, limits=limits, timeout=timeout) as client:
        async def one(index, url):
            async with semaphore:
                try:
                    data = await run_all_checks(url, client, checks, runtime)
                    return {"index": index, "url": url, "data": data, "error": None}
                except Exception as exc:
                    return {"index": index, "url": url, "data": None, "error": str(exc)}

        tasks = [asyncio.create_task(one(index, url)) for index, url in enumerate(urls)]
        results = []
        for task in asyncio.as_completed(tasks):
            result = await task
            if args.json:
                results.append(result)
            else:
                output.write(json.dumps(result, ensure_ascii=False) + "\n")
                output.flush()

    if args.json:
        output.write(json.dumps(sorted(results, key=lambda row: row["index"]), ensure_ascii=False, indent=2) + "\n")


def main():
    args = arguments()
    urls = collect_urls(args)
    if not urls:
        raise SystemExit("Укажите URL или --input со списком URL.")
    if not 1 <= args.concurrency <= 10 or args.timeout < 1 or (args.retries is not None and args.retries < 0):
        raise SystemExit("Проверьте concurrency (1–10), timeout (от 1) и retries (от 0).")
    if args.output:
        with args.output.open("w", encoding="utf-8") as output:
            asyncio.run(scan(urls, args, output))
    else:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        asyncio.run(scan(urls, args, sys.stdout))


if __name__ == "__main__":
    main()
