"""Minimal Prometheus exposition: counters and one latency histogram.

No client library, because the only thing being demonstrated is that the service
can report what it did. The text format is stable and easy to assert in tests.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

BUCKETS = (10, 25, 50, 100, 250, 500, 1000, float("inf"))


@dataclass
class Metrics:
    requests: Counter = field(default_factory=Counter)
    errors: Counter = field(default_factory=Counter)
    latency_buckets: Counter = field(default_factory=Counter)
    latency_sum: float = 0.0
    latency_count: int = 0
    decisions: Counter = field(default_factory=Counter)

    def observe(self, path: str, status: int, latency_ms: float, decision: str = "") -> None:
        self.requests[path] += 1
        if status >= 500:
            self.errors[path] += 1
        if decision:
            self.decisions[decision] += 1

        self.latency_sum += latency_ms
        self.latency_count += 1
        for bucket in BUCKETS:
            if latency_ms <= bucket:
                self.latency_buckets[bucket] += 1

    def render(self) -> str:
        lines = [
            "# HELP http_requests_total Requests by path.",
            "# TYPE http_requests_total counter",
        ]
        for path, count in sorted(self.requests.items()):
            lines.append(f'http_requests_total{{path="{path}"}} {count}')

        lines += [
            "# HELP http_errors_total 5xx responses by path.",
            "# TYPE http_errors_total counter",
        ]
        for path, count in sorted(self.errors.items()):
            lines.append(f'http_errors_total{{path="{path}"}} {count}')

        lines += [
            "# HELP request_latency_ms Request latency.",
            "# TYPE request_latency_ms histogram",
        ]
        cumulative = 0
        for bucket in BUCKETS:
            cumulative = self.latency_buckets[bucket]
            label = "+Inf" if bucket == float("inf") else f"{bucket:g}"
            lines.append(f'request_latency_ms_bucket{{le="{label}"}} {cumulative}')
        lines.append(f"request_latency_ms_sum {self.latency_sum:.3f}")
        lines.append(f"request_latency_ms_count {self.latency_count}")

        lines += [
            "# HELP score_decisions_total Decisions returned by the scorer.",
            "# TYPE score_decisions_total counter",
        ]
        for decision, count in sorted(self.decisions.items()):
            lines.append(f'score_decisions_total{{decision="{decision}"}} {count}')

        return "\n".join(lines) + "\n"
