"""Run local CIC_38 inference on prepared feature CSVs."""
import csv
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter, process_time
from types import SimpleNamespace

import numpy as np
import psutil

from security_ai.live.cic38 import CIC_38
from security_ai.live.cic38_shadow import LABELS
from security_ai.live.resource_usage import normalized_cpu_percent, rss_bytes
from security_ai.live.xgboost_shadow import load_model, probabilities

from .ai_client import ROOT


def score_csv(model, path):
    counts = np.zeros(len(LABELS), dtype=np.int64)
    attack_sum = 0.0
    prediction_seconds = 0.0
    batch = []

    def score_batch():
        nonlocal attack_sum, prediction_seconds
        started = perf_counter()
        probabilities_batch = probabilities(model, batch)
        prediction_seconds += perf_counter() - started
        scores = np.asarray(probabilities_batch)
        predicted = scores.argmax(axis=1)
        counts[:] += np.bincount(predicted, minlength=len(LABELS))
        attack_sum += float(scores[:, 1:].sum())
        batch.clear()

    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        try:
            header = [name.strip() for name in next(reader, [])]
            if len(header) != len(set(header)):
                raise ValueError("Tên cột bị trùng.")
            missing = [name for name in CIC_38 if name not in header]
            if missing:
                raise ValueError("Thiếu đặc trưng CIC_38: " + ", ".join(missing))
            columns = [header.index(name) for name in CIC_38]
            for row in reader:
                if not row:
                    continue
                if len(row) != len(header):
                    raise ValueError("Số trường khác với tiêu đề CSV.")
                batch.append([float(row[index]) for index in columns])
                if len(batch) == 128:
                    score_batch()
            if batch:
                score_batch()
        except (csv.Error, UnicodeError, ValueError) as error:
            raise ValueError(f"{path.name}, dòng {max(reader.line_num, 1)}: {error}") from error

    rows = int(counts.sum())
    if not rows:
        raise ValueError(f"{path.name}: CSV không có dòng dữ liệu.")
    return {"path": str(path), "rows": rows, "counts": counts.tolist(), "attack_sum": attack_sum,
            "prediction_seconds": prediction_seconds}


def evaluate_files(deployment, paths):
    if not paths:
        raise ValueError("Chọn ít nhất một file CSV.")
    settings = deployment.ai_config.get("xgboost_shadow", {})
    if tuple(settings.get("feature_order", ())) != CIC_38 or settings.get("label_mapping") != LABELS:
        raise ValueError("Tab Demo cần model CIC_38 ba nhãn được cấu hình trong Simulation Studio.")
    model = load_model({**settings, "artifact": ROOT / settings["artifact"]})
    wall_start = perf_counter()
    cpu_start = process_time()
    files = [score_csv(model, path) for path in paths]
    cpu_seconds = process_time() - cpu_start
    wall_seconds = perf_counter() - wall_start
    rows = sum(item["rows"] for item in files)
    counts = np.sum([item["counts"] for item in files], axis=0).tolist()
    return {"run_id": settings["run_id"], "files": files, "rows": rows, "counts": counts,
            "mean_attack": sum(item["attack_sum"] for item in files) / rows,
            "performance": {"prediction_seconds": sum(item["prediction_seconds"] for item in files),
                            "cpu_percent": normalized_cpu_percent(cpu_seconds, wall_seconds),
                            "rss_bytes": rss_bytes(psutil.Process())}}


def run_measured_files(deployment, paths):
    request = {"ai_config": deployment.ai_config, "paths": [str(path.resolve()) for path in paths]}
    completed = subprocess.run(
        [sys.executable, "-X", "utf8", "-B", "-m", "security_simulator.studio.csv_demo"],
        cwd=ROOT, input=json.dumps(request), encoding="utf-8", errors="replace", capture_output=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if completed.returncode:
        raise RuntimeError(completed.stderr.strip() or "Tiến trình dự đoán CSV đã dừng.")
    result = json.loads(completed.stdout)
    if "error" in result:
        raise ValueError(result["error"])
    return result


if __name__ == "__main__":
    request = json.load(sys.stdin)
    deployment = SimpleNamespace(ai_config=request["ai_config"])
    try:
        result = evaluate_files(deployment, [Path(path) for path in request["paths"]])
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as error:
        result = {"error": str(error)}
    print(json.dumps(result, allow_nan=False))
