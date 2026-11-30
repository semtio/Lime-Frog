"""PageSpeed settings and result columns for the combined SEO job."""
from dataclasses import dataclass, field
from .jobs import GoogleSpeedJob, GoogleSpeedRuntime, VALID_STRATEGIES, VALID_CATEGORIES

LABELS = {'performance': 'Performance', 'accessibility': 'Accessibility', 'best-practices': 'Best Practices', 'seo': 'SEO'}

@dataclass(frozen=True)
class PageSpeedOptions:
    strategies: tuple
    categories: tuple
    api_key: str = field(repr=False)
    concurrency: int = 5

    @classmethod
    def from_payload(cls, payload):
        if payload is None:
            return None
        if not isinstance(payload, dict):
            raise ValueError('Некорректные настройки PageSpeed')
        strategies = payload.get('strategies', [])
        categories = payload.get('categories', [])
        if not isinstance(strategies, list) or not isinstance(categories, list):
            raise ValueError('Стратегии и категории PageSpeed должны быть списками')
        if any(value not in VALID_STRATEGIES for value in strategies) or any(value not in VALID_CATEGORIES for value in categories):
            raise ValueError('Неизвестная стратегия или категория PageSpeed')
        if not strategies:
            return None
        if not categories:
            raise ValueError('Выберите хотя бы одну категорию PageSpeed')
        key = str(payload.get('api_key') or '').strip()
        if not key:
            raise ValueError('Укажите API-ключ PageSpeed или снимите обе стратегии')
        try:
            concurrency = max(1, min(int(payload.get('concurrency', 5)), 10))
        except (ValueError, TypeError):
            raise ValueError('Некорректное количество потоков PageSpeed') from None
        return cls(tuple(s for s in VALID_STRATEGIES if s in strategies), tuple(c for c in VALID_CATEGORIES if c in categories), key, concurrency)

    def runner(self, cancel):
        runner = GoogleSpeedJob('combined-seo', [], self.api_key, list(self.strategies), list(self.categories),
                                GoogleSpeedRuntime(self.concurrency, 120, 3, 2))
        runner._cancel = cancel
        return runner

    def initial_columns(self):
        columns = {}
        for strategy in self.strategies:
            prefix = 'PSI ' + strategy.title() + ' '
            for category in self.categories:
                columns[prefix + LABELS[category]] = None
            columns[prefix + 'Status'] = 'not_checked'
            columns[prefix + 'Error'] = ''
        return columns

    def result_columns(self, strategy, result):
        prefix = 'PSI ' + strategy.title() + ' '
        scores = result.get('scores') or {}
        columns = {prefix + LABELS[category]: scores.get(category) for category in self.categories}
        columns[prefix + 'Status'] = result.get('status', 'error')
        columns[prefix + 'Error'] = str(result.get('error') or '').replace(self.api_key, '[redacted]')
        return columns
