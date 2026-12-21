"""Measure sequential local model requests without downloading or unloading models."""
import hashlib
import math
import shutil
import subprocess
from statistics import median
from time import perf_counter


def gpu_snapshot():
    executable = shutil.which("nvidia-smi")
    if not executable:
        return None
    try:
        result = subprocess.run([executable, "--query-gpu=name,memory.total,memory.used",
                                 "--format=csv,noheader,nounits"], capture_output=True,
                                text=True, timeout=5, check=True)
        return result.stdout.strip().splitlines()
    except (OSError, subprocess.SubprocessError):
        return None


def measure(provider, model, prompt, runs=5, gpu_probe=gpu_snapshot, *, think=None):
    if (not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 4096
            or type(runs) is not int or not 2 <= runs <= 20):
        raise ValueError("Use a prompt of 1 to 4096 characters and 2 to 20 runs")
    if think is not None and type(think) is not bool:
        raise ValueError("Thinking mode must be a boolean")
    options = {} if think is None else {"think": think}
    provider.require_local_model(model)
    samples = []
    for _ in range(runs):
        first = None
        start = perf_counter()
        def receive(part):
            nonlocal first
            if part.strip() and first is None:
                first = perf_counter()
        answer = provider.chat_stream(model, [{"role": "user", "content": prompt}], receive, **options)
        elapsed = perf_counter() - start
        if first is None or not answer.strip():
            raise ValueError("Model returned no visible text")
        samples.append({"first_text_ms": round((first - start) * 1000, 3),
                        "total_ms": round(elapsed * 1000, 3), "characters": len(answer)})
    warm = sorted(row["total_ms"] for row in samples[1:])
    visible = sorted(row["first_text_ms"] for row in samples[1:])
    p95 = math.ceil(.95 * len(warm)) - 1
    return {"model": model, "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
            "requested_think": think, "runs": runs,
            "first_observed": samples[0], "subsequent": samples[1:],
            "subsequent_first_text_median_ms": median(visible),
            "subsequent_first_text_p95_ms": visible[p95],
            "subsequent_median_ms": median(warm),
            "subsequent_p95_ms": warm[p95],
            "gpu_system_snapshot_mib": gpu_probe(),
            "note": "First observed request may already be warm. GPU usage includes other processes."}
