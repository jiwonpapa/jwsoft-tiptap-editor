"""Measured authenticated route performance, bounded by unchanged product budgets."""

import gzip
import math
from pathlib import Path

from .files import ROOT, Json, Object, object_value, read_object, write_object
from .observation_validation import number

BUDGETS = {
    "bundleGzipBytes": 500 * 1024,
    "lazyImageEditorBundleGzipBytes": 450 * 1024,
    "routeToEditorP95Ms": 2500,
    "maxConcurrentInstances": 1,
}


def observations(value: Json) -> list[float]:
    if not isinstance(value, list) or len(value) < 5:
        raise ValueError("At least five browser performance observations required")
    values = [number(item) for item in value]
    if any(not math.isfinite(item) or item < 0 for item in values):
        raise ValueError("Invalid browser performance measurement")
    return values


def performance_budget(root: Path) -> Object:
    data = object_value(
        read_object(root / "test-results/parity/browser/evidence.json").get("performance")
    )
    times = sorted(observations(data.get("readyMs")))
    instances = observations(data.get("instances"))
    observed: Object = {
        "bundleGzipBytes": len(
            gzip.compress((root / "dist/js/plugin.iife.js").read_bytes(), compresslevel=9, mtime=0)
        ),
        "lazyImageEditorBundleGzipBytes": len(
            gzip.compress(
                (root / "dist/js/image-editor.iife.js").read_bytes(), compresslevel=9, mtime=0
            )
        ),
        "routeToEditorP95Ms": times[math.ceil(len(times) * 0.95) - 1],
        "maxConcurrentInstances": max(instances),
    }
    failures = [key for key, limit in BUDGETS.items() if number(observed[key]) > limit]
    if failures:
        raise ValueError(f"Performance budget exceeded: {', '.join(failures)}")
    output: Object = {
        "schemaVersion": 1,
        "status": "pass",
        "metricScope": "authenticated G7 route navigation until one editor instance is ready",
        "sampleCount": len(times),
        "budgets": {**BUDGETS},
        "observed": observed,
    }
    write_object(root / "test-results/parity/performance.json", output)
    return output


if __name__ == "__main__":
    performance_budget(ROOT)
