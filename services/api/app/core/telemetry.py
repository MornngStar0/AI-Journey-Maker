import time
from collections import defaultdict
from threading import Lock
from typing import Any

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider

from app.core.config import get_settings


class MetricsRegistry:
    """Thread-safe in-process observability counters and duration histograms."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._counters: dict[str, int] = defaultdict(int)
        self._timings: dict[str, list[float]] = defaultdict(list)

    def inc(self, name: str, amount: int = 1) -> None:
        with self._lock:
            self._counters[name] += amount

    def observe_ms(self, name: str, duration_ms: float) -> None:
        with self._lock:
            bucket = self._timings[name]
            bucket.append(round(duration_ms, 2))
            if len(bucket) > 500:
                del bucket[0 : len(bucket) - 500]

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            timing_summary = {}
            for key, values in self._timings.items():
                if values:
                    timing_summary[key] = {
                        "count": len(values),
                        "avg_ms": round(sum(values) / len(values), 2),
                        "max_ms": max(values),
                    }
            return {
                "counters": dict(self._counters),
                "timings": timing_summary,
            }


metrics = MetricsRegistry()


def configure_telemetry() -> None:
    settings = get_settings()
    if not settings.OTEL_ENABLED:
        return
    resource = Resource.create({"service.name": settings.OTEL_SERVICE_NAME})
    provider = TracerProvider(resource=resource)
    trace.set_tracer_provider(provider)


class StageTimer:
    """Context manager recording elapsed milliseconds into metrics."""

    def __init__(self, metric_name: str) -> None:
        self.metric_name = metric_name
        self.start = 0.0

    def __enter__(self) -> "StageTimer":
        self.start = time.perf_counter()
        return self

    def __exit__(self, *args: object) -> None:
        elapsed_ms = (time.perf_counter() - self.start) * 1000.0
        metrics.observe_ms(self.metric_name, elapsed_ms)
