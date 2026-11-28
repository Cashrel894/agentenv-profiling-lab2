#!/usr/bin/env python3
"""Run five cache-policy pairs, never sharing a host between active cases."""
import argparse
import copy
from dataclasses import asdict
from pathlib import Path
import json
import os
import shutil
import signal
import subprocess
import sys

from run_cache_pair import LAB, MODES, credentials, file_hash, now, save_new, service_snapshot

POLICIES = {"off": None, "1s": 1, "5s": 5, "10s": 10, "30s": 30}
BASELINE_POLICY = {"host_pre_run_enabled": True, "host_periodic_enabled": True, "host_periodic_interval_s": 30.0}
ADAPTERS = ("run_cache_sweep.py", "cache_pair_worker.py", "analyze_cache_pair.py")


def prepare_pair(baseline, frozen, name, interval):
    from agentenv_profiler.config import load_config
    from cache_pair_worker import validate_config

    run = LAB / "results/experiments" / name
    conf = LAB / "configs/experiments" / name
    run.mkdir()
    conf.mkdir()
    manifest = copy.deepcopy(frozen)
    manifest.update(campaign=name, created_at=now(), baseline_campaign=frozen["campaign"],
                    cache_control=dict(BASELINE_POLICY, host_periodic_enabled=interval is not None,
                                       host_periodic_interval_s=float(interval or 30)))
    source = LAB.parent / "agentenv-profiler"
    manifest["profiler"]["source_root"] = str(source / "src")
    helper = source / "scripts/analyze_cache_experiment.py"
    if file_hash(helper) != frozen["profiler"]["analysis_helper"]["sha256"]:
        raise ValueError("analysis_helper_drift")
    manifest["profiler"]["analysis_helper"]["path"] = str(helper)
    manifest["authorization"] = {"scoped_root": True, "scope": "本轮32并发宿主定时清缓存对照：沿用上次profiler、aenv限额与只读存储核验边界；不重启服务、不修改IOAccounting、不发布。"}
    manifest["host_preflight"] = frozen["sweep_host_preflight"]
    del manifest["sweep_host_preflight"]
    manifest["analysis_entrypoint"] = "scripts/analyze_cache_pair.py; frozen sweep adapter"
    for script in ADAPTERS:
        key = "scripts/" + script
        manifest["lab_files"][key] = file_hash(LAB / key)
    manifest["worker_sha256"] = manifest["lab_files"]["scripts/cache_pair_worker.py"]
    for mode in MODES:
        original = baseline / "effective" / (mode + ".toml")
        if file_hash(original) != frozen["configs"][mode]["sha256"]:
            raise ValueError("baseline_config_drift")
        before = load_config(original)
        if asdict(before.cache_control) != BASELINE_POLICY:
            raise ValueError("baseline_cache_policy")
        enabled = "true" if interval is not None else "false"
        text = original.read_bytes().replace(b"host_periodic_enabled = true\n", f"host_periodic_enabled = {enabled}\n".encode())
        text = text.replace(b"host_periodic_interval_s = 30.0\n", f"host_periodic_interval_s = {float(interval or 30)}\n".encode())
        path = conf / original.name
        with path.open("xb") as stream:
            stream.write(text)
        after = load_config(path)
        validate_config(after, mode, manifest["cache_control"])
        if (asdict(before) | {"cache_control": manifest["cache_control"]}) != asdict(after):
            raise ValueError("non_cache_config_drift")
        manifest["configs"][mode] = {"path": path.relative_to(LAB).as_posix(), "sha256": file_hash(path)}
    save_new(run / "manifest.json", manifest)
    return run, conf


def preflight(environment, baseline):
    service = service_snapshot(environment)
    group = Path("/sys/fs/cgroup/system.slice/aenv.service")
    io = subprocess.check_output(["systemctl", "show", "aenv.service", "-p", "IOAccounting", "--value"], text=True).strip()
    memory = (group / "memory.max").read_text().strip()
    (group / "io.stat").read_text()
    if (service["health_status"] != 204 or service["list_status"] != 200 or service["sandboxes_count"] != 0
            or service["service_active"] != "active" or service["service_pid"] != baseline["service"]["service_pid"]
            or io != baseline["io_accounting_after"] or memory != baseline["memory_max_before"]):
        raise RuntimeError("host_preflight")
    return {"service": service, "io_accounting": io, "memory_max": memory, "io_stat_readable": True}


def report(rows, outcome):
    def fmt(value):
        return "—" if value is None else f"{value:.3f}" if isinstance(value, float) else str(value)

    lines = ["# 32 并发：宿主定时清缓存对照", "",
             "每组业务时限 900s；所有组均在运行前清缓存一次。五个周期依序串行，每周期先 `keep_running` 后 `pause_resume`。",
             "固定窗从 32 个初代首调用全部成功后 60s 开始，长度 600s。未认证的固定窗指标留空。每组一次，结果仅作描述性比较。", "",
             f'通过场景认证及归档核验：{outcome["verified_runs"]}/10。' + (f' 异常：`{outcome["error"]}`。' if outcome["error"] else ""), "",
             "|定时周期|模式|状态|900s 成功调用|600s 吞吐（调用/s）|600s 平均延迟（ms）|600s 平均 RSS（MiB）|600s CPU（核秒）|定时成功 / 取消 / 漏过|清理起始间隔 P50（s）|",
             "|---|---|---|---:|---:|---:|---:|---:|---|---:|"]
    for row in rows:
        cache = row.get("periodic") or {}
        counts = " / ".join(fmt(cache.get(k)) for k in ("success", "cancelled", "missed")) if cache else "—"
        fields = ["禁用" if row["period"] == "off" else row["period"], row["mode"], row["status"]]
        fields.extend(fmt(row.get(k)) for k in ("successful_calls", "throughput", "latency_ms", "rss_mib", "cpu_s"))
        fields.extend((counts, fmt(cache.get("actual_start_interval_s", {}).get("p50"))))
        lines.append("|" + "|".join(fields) + "|")
    return "\n".join(lines) + "\n"


def collect(output):
    rows = []
    for label in POLICIES:
        pair = output / label
        path = pair / "analysis.json"
        cases = json.loads(path.read_text())["cases"] if path.exists() else {}
        for mode in MODES:
            case = cases.get(mode, {})
            row = {"period": label, "mode": mode, "status": "not_executed", "verified": False}
            if case:
                full = case.get("full_scene", {})
                window = case.get("group", {})
                metrics = case.get("certified_metrics", {})
                row.update(status=full.get("status", "failed_or_unrecorded"), verified=case.get("gate_passed") is True,
                           successful_calls=full.get("successful_calls"), periodic=(case.get("cache_controls") or {}).get("periodic"),
                           errors=case.get("errors", []))
                if case.get("call_window_certified"):
                    calls = window["calls"]
                    row.update(throughput=calls["successful_completions_per_s"],
                               latency_ms=calls["latency_components_ms"]["latency_ms"]["mean"])
                if metrics.get("rss"):
                    row["rss_mib"] = window["rss"]["mean_rss_mib"]
                if metrics.get("cpu"):
                    row["cpu_s"] = window["cpu"]["cpu_time_s"]
            archive = pair / mode / "raw-manifest.json"
            row["verified"] = row["verified"] and archive.is_file() and json.loads(archive.read_text()).get("verified") is True
            rows.append(row)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    baseline, output = args.baseline.resolve(), args.output.resolve()
    frozen = json.loads((baseline / "manifest.json").read_text())
    frozen["sweep_host_preflight"] = preflight(credentials(), frozen["host_preflight"])
    output.mkdir()
    adapters = output / "runner"
    adapters.mkdir()
    for script in ADAPTERS:
        shutil.copyfile(LAB / "scripts" / script, adapters / script)
    outcome = {"started_at": now(), "attempted_pairs": [], "error": None}
    child = None
    interrupted = None

    def cancel(signum, _frame):
        nonlocal interrupted
        interrupted = signum
        if child is not None:
            child.send_signal(signum)

    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, cancel)
    try:
        pairs = {label: prepare_pair(baseline, frozen, f"{output.name}-{label}", period) for label, period in POLICIES.items()}
        for label, (run, conf) in pairs.items():
            destination = output / label
            destination.mkdir()
            shutil.copytree(conf, destination / "effective")
            shutil.copyfile(run / "manifest.json", destination / "manifest.json")
        for label, (run, _) in pairs.items():
            if interrupted:
                break
            preflight(credentials(), frozen["host_preflight"])
            outcome["attempted_pairs"].append(label)
            print(f"PAIR_START {label}", flush=True)
            destination = output / label
            command = [sys.executable, "-B", str(LAB / "scripts/run_cache_pair.py"), "--campaign", str(run)]
            with (destination / "controller.log").open("x") as log, subprocess.Popen(
                    command, cwd=LAB, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) as child:
                for line in child.stdout:
                    log.write(line)
                    log.flush()
                    print(line, end="", flush=True)
                status = child.wait()
            child = None
            for entry in run.iterdir():
                if entry.name == "manifest.json":
                    continue
                if entry.is_dir():
                    shutil.copytree(entry, destination / entry.name, ignore=shutil.ignore_patterns("raw", ".storage-secondary-*"))
                else:
                    shutil.copyfile(entry, destination / entry.name)
            if status or not (destination / "analysis.json").is_file():
                outcome["error"] = f"pair_failed:{label}"
                break
            print(f"PAIR_FINISHED {label}", flush=True)
        if interrupted:
            outcome["error"] = f"signal:{interrupted}"
    except Exception as exc:
        outcome["error"] = type(exc).__name__
    rows = collect(output)
    outcome.update(finished_at=now(), verified_runs=sum(row["verified"] for row in rows))
    outcome["completed"] = outcome["verified_runs"] == len(POLICIES) * len(MODES) and not outcome["error"]
    save_new(output / "matrix.json", {"outcome": outcome, "runs": rows})
    with (output / "report.md").open("x") as stream:
        stream.write(report(rows, outcome))
    print("SWEEP_FINISHED " + json.dumps(outcome, ensure_ascii=False), flush=True)
    return 0 if outcome["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
