#!/usr/bin/env python3
"""只读认证900秒场景及另列的固定600秒窗口；只创建新的汇总文件。"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys

SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
from formal_workloads import TASK_IDS, STEP_IDS

MODES = ("keep_running", "pause_resume")
MIB = 1024 ** 2
SLOTS_PER_TASK = 8
CONCURRENCY = len(TASK_IDS) * SLOTS_PER_TASK


def number(value):
    if isinstance(value, bool) or value in (None, ""):
        return None
    try:
        result = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    return result if math.isfinite(result) else None


def safe(value):
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {str(k): safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [safe(v) for v in value]
    return value


def read_json(path, errors):
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(value, dict):
            raise ValueError("不是JSON对象")
        if safe(value) != value:
            raise ValueError("非有限JSON数值")
        return value
    except (OSError, ValueError, UnicodeError) as exc:
        errors.append(f"{path.name}: {type(exc).__name__}: {exc}")
        return {}


def read_rows(path, errors, jsonl=False):
    result = []
    try:
        with path.open(encoding="utf-8", newline="") as stream:
            if not jsonl:
                return list(csv.DictReader(stream))
            for line_index, line in enumerate(stream, 1):
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                    if not isinstance(row, dict) or safe(row) != row:
                        raise ValueError("不是有限JSON对象")
                    result.append(row)
                except ValueError as exc:
                    errors.append(f"{path.name}:{line_index}: {exc}")
    except (OSError, UnicodeError, csv.Error) as exc:
        errors.append(f"{path.name}: {type(exc).__name__}: {exc}")
    return result


def stats(values):
    values = sorted(v for value in values if (v := number(value)) is not None)
    def quantile(q):
        if not values:
            return None
        pos = (len(values) - 1) * q
        i = int(pos)
        return values[i] + (values[min(i + 1, len(values) - 1)] - values[i]) * (pos - i)
    return {"n": len(values), "mean": sum(values) / len(values) if values else None,
            "min": min(values) if values else None, "max": max(values) if values else None,
            "p50": quantile(.5), "p95": quantile(.95)}


def timing(rows):
    times = [number(row.get("timestamp_s")) for row in rows]
    gaps = [right - left for left, right in zip(times, times[1:])
            if left is not None and right is not None and right > left]
    known = [t for t in times if t is not None]
    return {"rows": len(rows), "first_s": known[0] if known else None,
            "last_s": known[-1] if known else None, "actual_interval_s": stats(gaps),
            "invalid_timestamp_rows": sum(t is None for t in times),
            "nonincreasing_intervals": sum(x is not None and y is not None and y <= x
                                          for x, y in zip(times, times[1:]))}


def valid(row):
    return str(row.get("complete", "")).lower() in ("true", "1") and not row.get("error")


def overlap(x, y, a, b):
    return max(0.0, min(y, b) - max(x, a))


def rss_window(rows, a, b):
    area = coverage = 0.0
    segments = []
    for left, right in zip(rows, rows[1:]):
        x, y = number(left.get("timestamp_s")), number(right.get("timestamp_s"))
        p, q = number(left.get("rss_bytes")), number(right.get("rss_bytes"))
        if (x is None or y is None or y <= x or p is None or q is None
                or p < 0 or q < 0 or not valid(left) or not valid(right)):
            continue
        dt = overlap(x, y, a, b)
        if not dt:
            continue
        lo, hi = max(x, a), min(y, b)
        # Never sum overlapping/backwards segments into apparent complete coverage.
        if segments and lo < segments[-1][1]:
            continue
        segments.append((lo, hi))
        u, v = p + (q - p) * (lo - x) / (y - x), p + (q - p) * (hi - x) / (y - x)
        area += (u + v) * .5 * dt / MIB
        coverage += dt
    complete = b > a and math.isclose(coverage, b - a, rel_tol=0, abs_tol=1e-6)
    return {"complete_window": complete, "coverage_s": coverage,
            "observed_rss_time_mib_s": area, "rss_time_mib_s": area if complete else None,
            "mean_rss_mib": area / (b - a) if complete else None,
            "timing": timing(rows), "method": "仅相邻有效点梯形积分；错误/未知点断开；不外推"}


def cpu_window(rows, a, b):
    fields = ("usage_usec", "user_usec", "system_usec")
    totals = [0.0, 0.0, 0.0]
    previous = None
    coverage = 0.0
    issues = []
    last_end = a
    for row in rows:
        try:
            t = number(row.get("timestamp_s"))
            raw = json.loads(row.get("raw_counters") or "{}")
            if t is None or not valid(row) or row.get("source") != "cgroup_cpu_stat" or not raw:
                raise ValueError("无效原始CPU点")
            current = {}
            for root, entry in raw.items():
                identity = entry["identity"]
                values = tuple(entry["counters"][key] for key in fields)
                if (entry.get("error") or identity is None or entry.get("identity_after") != identity
                        or any(type(v) is not int or v < 0 for v in values)):
                    raise ValueError("CPU身份/计数未验证")
                current[root] = (identity, values)
            if previous is not None:
                t0, before = previous
                if t <= t0 or before.keys() != current.keys():
                    raise ValueError("CPU时间/根集合不连续")
                deltas = [0, 0, 0]
                for root, (identity, values) in current.items():
                    old_identity, old = before[root]
                    if identity != old_identity or any(v < p for v, p in zip(values, old)):
                        raise ValueError("CPU身份变化/回退")
                    deltas = [d + v - p for d, v, p in zip(deltas, values, old)]
                dt = overlap(t0, t, a, b)
                if dt and max(t0, a) >= last_end:
                    coverage += dt
                    last_end = min(t, b)
                    totals = [total + delta / 1e6 * dt / (t - t0)
                              for total, delta in zip(totals, deltas)]
            previous = (t, current)
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            issues.append(str(exc))
            previous = None
    complete = b > a and math.isclose(coverage, b - a, rel_tol=0, abs_tol=1e-6)
    return {"complete_window": complete, "coverage_s": coverage,
            "cpu_time_s": totals[0] if complete else None,
            "cpu_user_time_s": totals[1] if complete else None,
            "cpu_system_time_s": totals[2] if complete else None,
            "observed_cpu_time_s": totals[0], "avg_cores": totals[0] / (b - a) if complete else None,
            "errors": dict(Counter(issues)), "timing": timing(rows),
            "method": "原始cgroup微秒计数差按区间重叠比例分配；假定区间内均匀发生"}


def io_window(rows, a, b):
    totals = [0.0, 0.0]
    covered = 0.0
    known_intervals = unknown_intervals = 0
    last_end = a
    for left, right in zip(rows, rows[1:]):
        x, y = number(left.get("timestamp_s")), number(right.get("timestamp_s"))
        if x is None or y is None or y <= x:
            continue
        dt = overlap(x, y, a, b)
        if not dt:
            continue
        rates = [number(right.get(key)) for key in ("read_bps", "write_bps")]
        counters = [[number(row.get(key)) for key in ("read_bytes", "write_bytes")]
                    for row in (left, right)]
        try:
            unknown = any("(unknown)" in json.dumps(json.loads(row.get("raw_counters") or "{}"))
                          for row in (left, right))
        except (ValueError, TypeError):
            unknown = True
        known = (valid(left) and valid(right) and not unknown
                 and all(v is not None and v >= 0 for values in counters for v in values)
                 and all(v is not None and v >= 0 for v in rates)
                 and all(q >= p for p, q in zip(*counters)) and max(x, a) >= last_end)
        if not known:
            unknown_intervals += 1
            continue
        covered += dt
        last_end = min(y, b)
        known_intervals += 1
        totals = [total + (q - p) * dt / (y - x)
                  for total, p, q in zip(totals, *counters)]
    complete = b > a and math.isclose(covered, b - a, rel_tol=0, abs_tol=1e-6)
    observed = dict(zip(("read_bytes", "write_bytes"), totals)) if known_intervals else None
    return {"complete_window": complete, "known_coverage_s": covered,
            "unknown_intervals": unknown_intervals, "known_intervals": known_intervals,
            "observed_bytes": observed, "full_window_bytes": observed if complete else None,
            "scope": "原生逻辑设备累计量；未知不补零，不当作物理盘IO", "timing": timing(rows)}


def payload_valid(call, index):
    markers = {
        TASK_IDS[0]: ("CPP_COMPILE_OK", "CPP_VERIFY ", "CPP_CLEAN_OK"),
        TASK_IDS[1]: ("AUDIO_INPUT ", "AUDIO_FFT ", "AUDIO_VERIFY "),
        TASK_IDS[2]: ("PAGE_DIAGNOSE_OK", "PAGE_WRITE_OK", "PAGE_COPY_OK", "PAGE_VERIFY "),
        TASK_IDS[3]: ("CSV_INPUT_OK", "CSV_TRANSFORM_OK", "CSV_VERIFY "),
    }
    marker = markers[call["task_id"]][index]
    lines = [line for line in (call.get("stdout") or "").splitlines() if line.startswith(marker)]
    if len(lines) != 1:
        return False
    if not marker.endswith(" "):
        return lines[0] == marker
    data = json.loads(lines[0][len(marker):])
    task = call["task_id"]
    if task == TASK_IDS[0]:
        return data == {"elements": 300000000, "bytes": 2400000000, "sum": 150003000}
    if task == TASK_IDS[1]:
        expected = {"seed": 2026, "bytes": 115200000} if index == 0 else {
            "seed": 2026, "pcm_bytes": 115200000, "frames": [28122, 2048], "fft_shape": [28122, 1025],
            "fft_dtype": "complex128", "fft_bytes": 461200800, "layer_count": 8,
            "layer_dtype": "float64", "layer_bytes": 1844803200, "finite": True}
        return (all(data.get(k) == v for k, v in expected.items()) and (index == 0 or
                (number(data.get("dc")) is not None and number(data.get("first_frame_sum")) is not None
                 and abs(data["dc"] - data["first_frame_sum"]) < 1e-8)))
    if task == TASK_IDS[2]:
        expected = {"bytes": 348160000, "sha256": "b2bca0f1ac216dbab5331e46c92fc806aee9676ecb9014ca8922f3df4cdd73e5"}
        return set(data) == {"dirty_pages.wal", "repaired.db"} and all(v == expected for v in data.values())
    names = {f"{prefix}customer_table_{i}.csv" for prefix in ("", "masked_") for i in range(4)}
    return set(data) == names and all(value == {
        "rows": 250000, "bytes": 27250046 if name.startswith("masked_") else 27000046,
        "sha256": "d289a6d6f0a8ccb4ddfab1763762f9bc9c23d5e047b2ea6921b370045079914a" if name.startswith("masked_") else
                  "e99db9f16215ea9e925db4c2f277ef6ed571bc358720311a5cfbfceeb85dec41"}
        for name, value in data.items())


def completed_generations(calls):
    groups = defaultdict(list)
    for call in calls:
        groups[(call.get("slot_id"), call.get("sandbox_id"), call.get("iteration"))].append(call)
    full = []
    for group in groups.values():
        ordered = sorted(group, key=lambda c: number(c.get("started_s")) or 0)
        steps = STEP_IDS.get(ordered[0].get("task_id"), ())
        if steps and tuple(c.get("step_id") for c in ordered) == steps and all(c.get("success") is True for c in ordered):
            full.append(ordered)
    return full


def call_metrics(calls, a=None, b=None):
    cohort = calls if a is None else [c for c in calls if number(c.get("started_s")) is not None and a <= c["started_s"] < b]
    finished = calls if a is None else [c for c in calls if number(c.get("finished_s")) is not None and a <= c["finished_s"] < b]
    good = [c for c in cohort if c.get("success") is True]
    generations = completed_generations(calls)
    return {"successful_calls": len(good), "failed_calls": sum(c.get("success") is False for c in cohort),
            "unknown_result_calls": sum(type(c.get("success")) is not bool for c in cohort),
            "start_cohort_calls": len(cohort),
            "latency_components_ms": {key: stats(c.get(key) for c in good) for key in
                ("latency_ms", "tool_execution_ms", "pause_ms", "pause_wait_ms", "resume_ms", "scheduling_ms")},
            "completed_calls": len(finished), "completed_successful_calls": sum(c.get("success") is True for c in finished),
            "successful_completions_per_s": sum(c.get("success") is True for c in finished) / (b - a) if a is not None else None,
            "calls_crossing_window_end": sum(number(c.get("finished_s")) is not None and c["finished_s"] >= b for c in cohort) if a is not None else None,
            "complete_generations": len(generations) if a is None else sum(a <= g[-1]["finished_s"] < b for g in generations),
            "fully_inside_generations": sum(a <= g[0]["started_s"] and g[-1]["finished_s"] < b for g in generations) if a is not None else len(generations),
            "latency_scope": "started_s起点纳入，保留完整延迟（含窗后返回）；吞吐以finished_s计数"}


def validate_configuration(config, scene, mode, policy):
    errors = []
    native, metrics, resources = (config.get(k, {}) for k in ("execution", "metrics", "resources"))
    try:
        counts = dict(native.get("task_counts", []))
    except (ValueError, TypeError):
        counts = {}
    expected = dict.fromkeys(TASK_IDS, SLOTS_PER_TASK)
    thinking = native.get("thinking_time", {})
    if (counts != expected or native.get("modes") != [mode] or native.get("repeat") is not True
            or native.get("max_duration_s") != 900 or native.get("sandbox_timeout_s") != 3600
            or thinking.get("mode") != "uniform" or thinking.get("min_s") != 3 or thinking.get("max_s") != 15):
        errors.append(f"实际执行配置不是四任务各{SLOTS_PER_TASK}槽、uniform3—15、repeat、900s/3600s")
    if set(metrics.get("enabled", [])) != {"rss", "io", "cpu", "tool_call_latency"}:
        errors.append("实际指标集合不符合rss/io/cpu/latency")
    for key in ("rss", "io", "cpu"):
        if metrics.get(key, {}).get("interval_s") != .1:
            errors.append(key + "整组采样间隔不是0.1s")
    if metrics.get("sandbox", {}) != {"enabled": True, "interval_s": 1.0}:
        errors.append("代表槽采样不是开启的1s")
    if resources.get("memory_mib") != 200704 or resources.get("cpu_cores") is not None:
        errors.append("实际内存不是200704MiB或添加了CPU限额")
    cache = config.get("cache_control", {})
    if not policy or cache != policy:
        errors.append("实际清缓存配置与冻结策略不一致")
    if scene.get("mode") != mode or scene.get("concurrency") != CONCURRENCY or scene.get("task_counts") != expected:
        errors.append(f"场景模式/{CONCURRENCY}槽/任务数不符")
    actual = scene.get("resources", {})
    if (actual.get("applied") not in ({"memory.max": str(200704 * MIB)}, {"memory.max": 200704 * MIB})
            or actual.get("restored") is not True):
        errors.append("原生memory.max应用或恢复未证实")
    return errors


def trajectory_evidence(scene, calls, lifecycle, b, errors):
    metadata = scene.get("sandbox_results", {})
    by_id = defaultdict(list)
    for call in calls:
        by_id[call.get("sandbox_id")].append(call)
    slots = defaultdict(list)
    first = []
    generations = {g[0].get("sandbox_id") for g in completed_generations(calls)}
    for sid, info in metadata.items():
        slot, iteration, task = info.get("slot_id"), info.get("iteration"), info.get("task_id")
        if type(slot) is not int or not 0 <= slot < CONCURRENCY or type(iteration) is not int or iteration < 1 or task not in TASK_IDS:
            errors.append("世代元数据含非法槽/轮次/任务")
            continue
        group = sorted(by_id[sid], key=lambda c: number(c.get("started_s")) or 0)
        steps = STEP_IDS[task]
        for index, call in enumerate(group):
            if (index >= len(steps) or call.get("step_id") != steps[index]
                    or call.get("slot_id") != slot or call.get("iteration") != iteration
                    or call.get("task_id") != task or call.get("is_first") is not (index == 0)):
                errors.append(sid + ": 调用步序/槽/轮次不连续")
            start, finish, latency = (number(call.get(k)) for k in ("started_s", "finished_s", "latency_ms"))
            if (start is None or finish is None or latency is None or finish < start
                    or not math.isclose(latency, 1000 * (finish - start), rel_tol=0, abs_tol=.001)):
                errors.append(sid + ": 调用计时无效")
            if call.get("success") is not True or call.get("exit_code") != 0:
                errors.append(sid + ": 业务调用失败或结果未知")
            else:
                try:
                    if index >= len(steps) or not payload_valid(call, index):
                        errors.append(sid + ": 工具验收数据不符")
                except (ValueError, KeyError, TypeError, AttributeError, IndexError):
                    errors.append(sid + ": 工具验收记录无效")
            if index and start is not None and number(group[index - 1].get("finished_s")) is not None:
                gap = start - group[index - 1]["finished_s"]
                if not 3 - 1e-6 <= gap <= 15 + 1e-6:
                    errors.append(sid + ": thinking间隔不在3—15s")
        if iteration == 1 and group and group[0].get("success") is True and group[0].get("is_first") is True and number(group[0].get("finished_s")) is not None:
            first.append((slot, task, group[0]["finished_s"]))
        slots[slot].append((iteration, sid, info, group))
    if set(by_id) - set(metadata):
        errors.append("调用含未登记沙箱")
    chains = []
    task_slots = Counter()
    for slot, entries in sorted(slots.items()):
        entries.sort(key=lambda entry: entry[0])
        task_slots[entries[0][2]["task_id"]] += 1
        if [e[0] for e in entries] != list(range(1, len(entries) + 1)) or len({e[2]["task_id"] for e in entries}) != 1:
            errors.append(f"槽{slot}: 世代缺轮/重复/跨任务")
        for previous, current in zip(entries, entries[1:]):
            killed, created = number(previous[2].get("kill_finished_s")), number(current[2].get("create_started_s"))
            if previous[1] not in generations or previous[2].get("kill_success") is not True or killed is None or created is None or killed > created:
                errors.append(f"槽{slot}: 旧代未完成/未删除或新代过早创建")
        chain_calls = [call for entry in entries for call in entry[3]]
        successors = [c for c in chain_calls if b is not None and c.get("success") is True and number(c.get("started_s")) is not None and c["started_s"] >= b]
        successor = min(successors, key=lambda c: c["started_s"]) if successors else None
        chains.append({"slot_id": slot, "task_id": entries[0][2]["task_id"],
                       "sandbox_ids": [entry[1] for entry in entries], "generations": len(entries),
                       "complete_generations": sum(e[1] in generations for e in entries),
                       "successor": {k: successor.get(k) for k in ("sandbox_id", "iteration", "step_id", "started_s", "finished_s")} if successor else None})
        if b is not None and successor is None:
            errors.append(f"槽{slot}: 缺少窗后成功后继调用")
    if set(slots) != set(range(CONCURRENCY)) or task_slots != Counter(dict.fromkeys(TASK_IDS, SLOTS_PER_TASK)):
        errors.append(f"未确认四任务各{SLOTS_PER_TASK}独立槽")
    ready = max(t for _, _, t in first) if len(first) == CONCURRENCY and len({s for s, _, _ in first}) == CONCURRENCY else None
    if ready is None:
        errors.append(f"未确认{CONCURRENCY}个初代首调用均成功完成")
    # Native lifecycle logs have two rows per event; inspect final states only.
    events = {}
    for event in lifecycle:
        events.setdefault(event.get("event_id"), {}).update(event)
    cancelled = [event for event in events.values() if str(event.get("error") or "").startswith("CancelledError")]
    incomplete = [sid for sid in metadata if sid not in generations]
    return ready, chains, {"cancelled_lifecycle_events": len(cancelled),
                           "cancelled_lifecycle_by_kind": dict(Counter(e.get("event") for e in cancelled)),
                           "incomplete_generations": len(incomplete), "incomplete_generation_ids": incomplete}


def load_auxiliary(case, manifest, scene_dir, diagnostics):
    source = manifest.get("profiler", {}).get("source_root")
    if not source:
        diagnostics.append("manifest缺少profiler.source_root；不加载旧安装包")
        return {}, None
    source = Path(source).resolve()
    script = source.parent / "scripts" / "analyze_cache_experiment.py"
    try:
        frozen = manifest.get("profiler", {}).get("analysis_helper", {})
        if frozen.get("path") != str(script) or frozen.get("sha256") != hashlib.sha256(script.read_bytes()).hexdigest():
            raise ImportError("辅助分析路径或SHA256与manifest不一致")
        spec = importlib.util.spec_from_file_location("_cache_pair_native_analysis", script)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        physical_module = sys.modules[module.physical_io_samples.__module__]
        if not Path(physical_module.__file__).resolve().is_relative_to(source):
            raise ImportError("物理IO辅助模块不来自冻结src")
        result = module.analyze_scenario(scene_dir)
        result["analysis_source"] = {"path": str(script), "sha256": hashlib.sha256(script.read_bytes()).hexdigest()}
        return result, module
    except (OSError, ImportError, ValueError, AttributeError, TypeError, KeyError) as exc:
        diagnostics.append("来源analyze_scenario不可复用: " + type(exc).__name__ + ": " + str(exc))
        return {}, None


def cache_evidence(root, scene, events, errors, policy):
    cache = scene.get("cache_control", {})
    result = {"native_periodic": cache, "native_pre_run": root.get("cache_control")}
    for phase in ("before_run", "periodic"):
        selected = [event for event in events if event.get("kind") == "host" and event.get("phase") == phase]
        succeeded = [e for e in selected if e.get("success") is True and not e.get("error") and not e.get("action_error")]
        failed = [e for e in selected if e.get("action_error") or (e.get("success") is not True and not e.get("cancelled"))]
        starts = [t for e in selected if (t := number(e.get("started_s"))) is not None]
        result[phase] = {"events": len(selected), "success": len(succeeded), "failure": len(failed),
                         "cancelled": sum(e.get("cancelled") is True for e in selected),
                         "actual_start_interval_s": stats(y - x for x, y in zip(starts, starts[1:])),
                         "duration_s": stats(e.get("duration_s") for e in selected)}
        if failed:
            errors.append(phase + ": 缓存清理失败")
        for event in succeeded:
            if event.get("host_action") != {"sync": True, "eviction": "drop_caches"} or not event.get("before") or not event.get("after"):
                errors.append(phase + ": 缓存清理成功缺少sync/drop与前后观测证据")
    periodic = result["periodic"]
    preparation = root.get("cache_control") or {}
    if (result["before_run"]["success"] != 1 or result["before_run"]["events"] != 1
            or preparation.get("status") != "completed" or preparation.get("policy") != policy
            or preparation.get("pre_run_executions") != 1 or preparation.get("errors") != 0):
        errors.append("运行前清缓存成功证据不完整")
    if policy.get("host_periodic_enabled") is True:
        periodic["missed"] = cache.get("periodic_missed_intervals")
        if (cache.get("policy") != policy or periodic["success"] == 0 or cache.get("errors") != 0
                or cache.get("events") != periodic["events"] or cache.get("periodic_executions") != periodic["events"]
                or type(periodic["missed"]) is not int or periodic["missed"] < 0):
            errors.append("定时清缓存执行与漏过计数证据不一致")
    elif policy.get("host_periodic_enabled") is False:
        periodic["missed"] = 0
        if "cache_control" in scene or periodic["events"]:
            errors.append("禁用定时清缓存的组出现定时清理记录")
    else:
        errors.append("缺少冻结定时清缓存策略")
    return result


def execution_evidence(execution, control, scene, manifest, errors):
    for flag in ("cleanup_verified", "lifecycle_complete", "storage_before_verified", "storage_verified", "controls_restored", "oom_check_complete"):
        if execution.get(flag) is not True:
            errors.append("execution." + flag + "缺失或未通过")
    if execution.get("returncode") != 0:
        errors.append("执行返回码非0或缺失")
    owned = execution.get("owned_sandbox_ids")
    probes = execution.get("cleanup_probes", execution.get("probes"))
    metadata = scene.get("sandbox_results", {})
    if (not isinstance(owned, list) or any(not isinstance(sid, str) for sid in owned)
            or len(owned) != len(set(owned)) or set(owned) != set(metadata)
            or not isinstance(probes, dict) or set(probes) != set(owned or [])
            or any(type(value) is not int or value != 404 for value in (probes or {}).values())):
        errors.append("owned IDs/原生登记/逐ID清理404集合不一致")
    deltas = execution.get("oom_deltas")
    if not isinstance(deltas, dict) or not deltas or any(type(v) is not int or v != 0 for v in deltas.values()):
        errors.append("OOM增量未知、非0或非法")
    for flag in ("source_unchanged", "config_unchanged", "controls_restored",
                 "service_unchanged", "oom_check_complete", "summary_ids_complete"):
        if control.get(flag) is not True:
            errors.append("control." + flag + "缺失或未通过")
    unchanged = control.get("unchanged_unconfigured_dimensions")
    if not isinstance(unchanged, dict) or not unchanged or any(v is not True for v in unchanged.values()):
        errors.append("未配置控制维度未全部保持不变")
    if control.get("status") != "completed" or control.get("errors") != []:
        errors.append("worker未完整成功")
    provenance = control.get("provenance", {})
    profiler = manifest.get("profiler", {})
    if (not profiler.get("head") or provenance.get("profiler_head") != profiler.get("head")
            or provenance.get("source_root") != profiler.get("source_root")
            or not profiler.get("files")
            or provenance.get("source_sha256_before") != profiler.get("files")
            or provenance.get("source_sha256_after") != profiler.get("files")):
        errors.append("源码来源/完整SHA/冻结文件哈希未证实")
    frozen_config = manifest.get("configs", {}).get(scene.get("mode"), {})
    if (not frozen_config.get("sha256")
            or provenance.get("config_sha256_before") != frozen_config.get("sha256")
            or provenance.get("config_sha256_after") != frozen_config.get("sha256")):
        errors.append("实际配置与manifest冻结哈希不一致")
    if manifest.get("memory_mib") != 200704 or manifest.get("authorization", {}).get("scoped_root") is not True:
        errors.append("限额与本轮root授权manifest缺失")
    if execution.get("worker_control") != control:
        errors.append("execution.worker_control与control.json不一致")
    before, after = control.get("before", {}), control.get("after", {})
    old, new = before.get("controls", {}), after.get("controls", {})
    names = ("memory.max", "memory.high", "cpu.max", "memory.swap.max", "io.max")
    if (before.get("errors") != [] or after.get("errors") != []
            or any(name not in old or name not in new or old[name] != new[name] for name in names)
            or not before.get("group_root") or before.get("group_root") != after.get("group_root")
            or not before.get("service") or before.get("service") != after.get("service")):
        errors.append("前后快照控制值/根身份/服务身份未证实恢复")
    try:
        old_events = {key: int(value) for key, value in (line.split() for line in old["memory.events"].splitlines())}
        new_events = {key: int(value) for key, value in (line.split() for line in new["memory.events"].splitlines())}
        recomputed = {key: new_events[key] - old_events[key] for key in ("oom", "oom_kill", "oom_group_kill")
                      if key in old_events or key in new_events}
        if not {"oom", "oom_kill"} <= recomputed.keys() or recomputed != deltas or any(recomputed.values()):
            errors.append("OOM原始计数与汇总不一致或发生OOM")
    except (KeyError, TypeError, ValueError, AttributeError):
        errors.append("OOM原始快照不完整")
    return {"returncode": execution.get("returncode"),
            **{key: execution.get(key) for key in ("cleanup_verified", "lifecycle_complete", "storage_verified", "controls_restored", "oom_check_complete", "oom_deltas")},
            "owned_sandbox_count": len(owned) if isinstance(owned, list) else None}


def group_reading_evidence(scene, samples, errors):
    """核验全程真实读取，不把IO未知速率或代表RSS生命周期缺口当作读取错误。"""
    metrics = scene.get("metrics", {})
    result = {}
    for name in ("rss", "io", "cpu", "host_io"):
        complete_key, errors_key = name + "_complete", name + "_errors"
        summary_complete = metrics.get(complete_key)
        native_complete = scene.get(complete_key) if name != "host_io" else None
        native_errors = metrics.get(errors_key)
        rows = samples[name]
        invalid_rows = 0
        for row in rows:
            timestamp = number(row.get("timestamp_s"))
            invalid = not valid(row) or timestamp is None or timestamp < 0
            if name == "rss":
                value = number(row.get("rss_bytes"))
                invalid = invalid or value is None or value < 0
            invalid_rows += bool(invalid)
        times = [number(row.get("timestamp_s")) for row in rows]
        nonincreasing = 0 if name == "host_io" else sum(
            left is not None and right is not None and right <= left
            for left, right in zip(times, times[1:]))
        verified = (summary_complete is True and native_errors == [] and bool(rows)
                    and not invalid_rows and not nonincreasing
                    and (name == "host_io" or native_complete is True))
        result[name] = {"verified": verified, "metrics_complete": summary_complete,
                        "scene_complete": native_complete, "native_errors": native_errors,
                        "raw_rows": len(rows), "invalid_or_error_rows": invalid_rows,
                        "nonincreasing_intervals": nonincreasing}
        if not verified:
            errors.append(name + ": 全程整组读取完整性标志/错误列表/原始行未通过")
    return result


def analyze_case(case):
    """返回JSON-safe认证结果，不写文件；gate_passed用于controller两次执行间门禁。"""
    case = Path(case).resolve()
    errors, diagnostics = [], []
    result = {"schema_version": 1, "mode": case.name, "case": str(case), "certified": False,
              "gate_passed": False, "errors": errors, "diagnostics": diagnostics, "window": None,
              "full_scene": {}, "group": {}, "representatives": [], "cache_controls": {}, "auxiliary": {}}
    if case.name not in MODES:
        errors.append("只接受keep_running/pause_resume")
        return result
    if not case.exists():
        result["full_scene"] = {"status": "not_executed", "successful_calls": None, "failed_calls": None,
                                "cancelled_unfinished_calls": None}
        errors.append("模式未执行")
        return result
    root = read_json(case / "raw" / "summary.json", errors)
    execution = read_json(case / "execution.json", errors)
    control = read_json(case / "control.json", errors)
    manifest = read_json(case.parent / "manifest.json", errors)
    result["execution_record"] = execution
    result["control"] = control
    scenes = root.get("scenarios", [])
    if not isinstance(scenes, list) or len(scenes) != 1:
        errors.append("原生summary缺失或不是恰一个场景")
        result["full_scene"] = {"status": "failed_or_unrecorded", "successful_calls": None,
                                "failed_calls": None, "cancelled_unfinished_calls": None}
        return safe(result)
    scene = scenes[0]
    scene_dir = case / "raw" / "mixed" / case.name / f"concurrency-{CONCURRENCY}"
    scene_summary = read_json(scene_dir / "summary.json", errors)
    if scene_summary != scene:
        errors.append("场景summary与根summary不一致")
    calls = read_rows(scene_dir / "calls.jsonl", errors, True)
    lifecycle = read_rows(scene_dir / "lifecycle.jsonl", errors, True)
    cache_events = read_rows(case / "raw" / "cache_control.jsonl", errors, True)
    policy = manifest.get("cache_control", {})
    periodic_path = scene_dir / "cache_control.jsonl"
    if policy.get("host_periodic_enabled") is True or periodic_path.exists():
        cache_events += read_rows(periodic_path, errors, True)
    config_errors = validate_configuration(root.get("config", {}), scene, case.name, policy)
    errors.extend(config_errors)
    result["configuration_valid"] = not config_errors
    result["actual_configuration"] = {"execution": root.get("config", {}).get("execution"),
        "metrics": root.get("config", {}).get("metrics"), "resources": root.get("config", {}).get("resources"),
        "cache_control": root.get("config", {}).get("cache_control")}
    safety_errors = []
    result["execution"] = execution_evidence(execution, control, scene, manifest, safety_errors)
    errors.extend(safety_errors)
    result["execution_verified"] = not safety_errors
    result["control"] = control
    business_errors = []
    ready, chains, cancellation = trajectory_evidence(scene, calls, lifecycle, None, business_errors)
    result["business_valid"] = not business_errors and scene.get("status") == "time_limit_reached" and scene.get("errors") == []
    errors.extend(business_errors)
    if scene.get("status") != "time_limit_reached" or scene.get("errors") != []:
        errors.append("全场景非正常900s时限结束或有原生错误")
    result["full_scene"] = {"status": scene.get("status"), "native_errors": scene.get("errors"),
        "native_metrics": scene.get("metrics"),
        **call_metrics(calls), **cancellation, "configured_duration_s": 900,
        "cancelled_unfinished_calls": None,
        "cancelled_unfinished_note": "原生调用仅返回后落盘；未记录工具调用开始，无法区别截止时思考/采样/在途工具。未完成代数不是取消调用数。"}
    cache_errors = []
    result["cache_controls"] = cache_evidence(root, scene, cache_events, cache_errors, policy)
    result["cache_verified"] = not cache_errors
    errors.extend(cache_errors)
    result["full_scene_certified"] = (result["execution_verified"] and result["configuration_valid"]
                                      and result["business_valid"] and not errors)
    auxiliary, module = load_auxiliary(case, manifest, scene_dir, diagnostics)
    result["auxiliary"] = auxiliary
    result["full_scene"]["elapsed_including_cleanup_s"] = auxiliary.get("duration_s")
    rss_rows = read_rows(scene_dir / "rss.csv", errors)
    cpu_rows = read_rows(scene_dir / "cpu.csv", errors)
    io_rows = read_rows(scene_dir / "io.csv", errors)
    host_rows = read_rows(scene_dir / "host_io.csv", errors)
    reading_errors = []
    result["group_reading_integrity"] = group_reading_evidence(
        scene, {"rss": rss_rows, "cpu": cpu_rows, "io": io_rows, "host_io": host_rows}, reading_errors)
    result["group_reading_verified"] = not reading_errors
    errors.extend(reading_errors)
    result["full_scene_certified"] = result["full_scene_certified"] and result["group_reading_verified"]
    elapsed = number(auxiliary.get("duration_s"))
    if elapsed is None:
        try:
            start = datetime.fromisoformat(scene["started_at"].replace("Z", "+00:00"))
            finish = datetime.fromisoformat(scene["finished_at"].replace("Z", "+00:00"))
            elapsed = number((finish - start).total_seconds())
        except (KeyError, TypeError, ValueError, AttributeError):
            diagnostics.append("场景实际起止时间缺失")
    result["full_scene"]["elapsed_including_cleanup_s"] = elapsed
    result["full_scene"]["successful_completions_per_elapsed_s"] = (
        result["full_scene"]["successful_calls"] / elapsed if elapsed is not None and elapsed > 0 else None)
    result["full_scene"]["throughput_denominator_note"] = "原生started_at至finished_at实测时间，含清理；不是将900s改作600s"
    if elapsed is not None and elapsed > 0:
        result["full_scene"]["resources"] = {"rss": rss_window(rss_rows, 0, elapsed),
            "cpu": cpu_window(cpu_rows, 0, elapsed), "io": io_window(io_rows, 0, elapsed),
            "scope": "从场景起点至原生finished_at（含清理）；未覆盖初末不外推，完整值为null"}
    if ready is not None:
        a, b = ready + 60, ready + 660
        successor_errors = []
        by_slot = defaultdict(list)
        for call in calls:
            by_slot[call.get("slot_id")].append(call)
        for chain in chains:
            successors = [c for c in by_slot[chain["slot_id"]] if c.get("success") is True
                          and number(c.get("started_s")) is not None and c["started_s"] >= b]
            successor = min(successors, key=lambda c: c["started_s"]) if successors else None
            chain["successor"] = {key: successor.get(key) for key in
                                  ("sandbox_id", "iteration", "step_id", "started_s", "finished_s")} if successor else None
            if successor is None:
                successor_errors.append(f"槽{chain['slot_id']}: 缺少窗后成功后继调用")
        errors.extend(successor_errors)
        result["call_window_certified"] = result["full_scene_certified"] and not successor_errors and elapsed is not None and elapsed >= b
        rss, cpu, io = rss_window(rss_rows, a, b), cpu_window(cpu_rows, a, b), io_window(io_rows, a, b)
        call_window = call_metrics(calls, a, b)
        covered = rss["complete_window"] and cpu["complete_window"]
        result["window"] = {"ready_s": ready, "start_s": a, "end_s": b, "duration_s": 600,
            "covered": covered, "certified": False,
            "definition": f"初代{CONCURRENCY}个首调用全部成功finished_s最大值+60s开始，固定600s；绝不缩窗，不将900s当600s"}
        if not covered:
            errors.append("固定600s窗口RSS/CPU覆盖不足，不缩窗")
        result["group"] = {"rss": rss, "cpu": cpu, "io": io, "calls": call_window}
        if module is not None:
            intervals = module.physical_intervals(io_rows, host_rows)
            result["group"]["physical_io"] = module.physical_summary(intervals, b, [[a, b]])
    result["trajectories"] = chains
    sampling = scene.get("sandbox_sampling", {})
    selected = sampling.get("representative_slots", {})
    if not isinstance(selected, dict) or set(selected) != set(TASK_IDS) or len(set(selected.values())) != 4:
        errors.append("代表槽选择未确认每任务一个固定槽")
        selected = {}
    result["representative_selection"] = sampling
    for sid, info in scene.get("sandbox_results", {}).items():
        if info.get("slot_id") != selected.get(info.get("task_id")):
            continue
        # Do not even request CSVs for nonrepresentative generations.
        directory = scene_dir / "sandboxes" / sid
        detail_errors = []
        rows = read_rows(directory / "rss.csv", detail_errors)
        valid_points = sum(valid(row) and number(row.get("rss_bytes")) is not None and number(row.get("rss_bytes")) >= 0 for row in rows)
        metadata = info.get("metrics", {}).get("sandbox_sampling", {})
        result["representatives"].append({"sandbox_id": sid, "slot_id": info.get("slot_id"),
            "task_id": info.get("task_id"), "iteration": info.get("iteration"), "rss_rows": len(rows),
            "valid_rss_points": valid_points, "unknown_or_invalid_rss_points": len(rows) - valid_points,
            "periodic_ticks": metadata.get("periodic_observations"), "missed_ticks": metadata.get("missed_ticks"),
            "sampling": metadata, "actual_timing": timing(rows), "diagnostics": detail_errors,
            "scope": "仅选中槽此代的点观测；不扩成64槽，不要求代表槽覆盖整组600s"})
    result["representative_sampling_totals"] = scene.get("metrics", {}).get("sandbox_sampling")
    result["errors"] = list(dict.fromkeys(errors))
    result["certified"] = not result["errors"] and result["window"] is not None
    result["gate_passed"] = result["full_scene_certified"]
    if result["window"]:
        result["window"]["certified"] = result["certified"]
    result["certified_metrics"] = {
        metric: result.get("call_window_certified", False) and result["group"].get(metric, {}).get("complete_window", False)
        for metric in ("rss", "cpu", "io")}
    return safe(result)


def comparisons(cases):
    keep, pause = (cases[mode] for mode in MODES)
    result = {"full_scene": {}, "fixed_600s": {}, "direction": "pause_resume相对keep_running；RSS savings为keep-pause"}
    full_valid = all(case.get("full_scene_certified") for case in (keep, pause))
    for key in ("successful_calls", "failed_calls", "complete_generations"):
        x, y = keep.get("full_scene", {}).get(key), pause.get("full_scene", {}).get(key)
        result["full_scene"][key] = {"keep_running": x, "pause_resume": y,
            "formal_delta": y - x if full_valid and x is not None and y is not None else None}
    def pair(name, x, y, valid_pair, savings=False, section="fixed_600s"):
        result[section][name] = {"keep_running": x, "pause_resume": y,
            "formal_delta": (x - y if savings else y - x) if valid_pair and x is not None and y is not None else None,
            "diagnostic_delta": (x - y if savings else y - x) if x is not None and y is not None else None,
            "formal": bool(valid_pair and x is not None and y is not None)}
    full_latency = [c.get("full_scene", {}).get("latency_components_ms", {}).get("latency_ms", {}).get("mean") for c in (keep, pause)]
    pair("mean_latency_delta_ms", *full_latency, full_valid, section="full_scene")
    full_throughput = [c.get("full_scene", {}).get("successful_completions_per_elapsed_s") for c in (keep, pause)]
    pair("throughput_delta_calls_per_elapsed_s", *full_throughput, full_valid, section="full_scene")
    for name, metric, field, savings in (("mean_rss_savings_mib", "rss", "mean_rss_mib", True),
                                        ("cpu_time_delta_s", "cpu", "cpu_time_s", False)):
        values = [c.get("full_scene", {}).get("resources", {}).get(metric, {}).get(field) for c in (keep, pause)]
        pair(name, *values, full_valid, savings, section="full_scene")
    call_pair_valid = all(c.get("call_window_certified") for c in (keep, pause))
    for name, metric, field, savings in (("mean_rss_savings_mib", "rss", "mean_rss_mib", True),
                                        ("cpu_time_delta_s", "cpu", "cpu_time_s", False),
                                        ("throughput_delta_calls_per_s", "calls", "successful_completions_per_s", False)):
        valid_pair = call_pair_valid if metric == "calls" else all(c.get("certified_metrics", {}).get(metric) for c in (keep, pause))
        pair(name, keep.get("group", {}).get(metric, {}).get(field), pause.get("group", {}).get(metric, {}).get(field), valid_pair, savings)
    x, y = [c.get("group", {}).get("calls", {}).get("latency_components_ms", {}).get("latency_ms", {}).get("mean") for c in (keep, pause)]
    pair("mean_latency_delta_ms", x, y, call_pair_valid)
    rss = result["fixed_600s"]["mean_rss_savings_mib"]
    rss["formal_savings_fraction"] = rss["formal_delta"] / rss["keep_running"] if rss["formal"] and rss["keep_running"] else None
    return safe(result)


def render_report(analysis):
    policy = analysis["cache_control"]
    period = f'{policy["host_periodic_interval_s"]:g}s' if policy["host_periodic_enabled"] else "禁用"
    lines = [f"# {CONCURRENCY}槽常驻／暂停恢复：宿主定时清缓存{period}", "", "运行前宿主清缓存保持开启。每模式各一次，固定顺序先常驻后暂停恢复；只作描述性对比。",
             "900s是实际运行时限；下列固定600s是另行定义的分析窗口，覆盖不足不缩短。", "",
             "## 全场景（主比较）", "", "|模式|运行状态|成功调用|失败调用|取消/未完成调用|完整代数|认证|",
             "|---|---|---:|---:|---|---:|---|"]
    for mode, case in analysis["cases"].items():
        full = case.get("full_scene", {})
        lines.append(f"|{mode}|{full.get('status')}|{full.get('successful_calls')}|{full.get('failed_calls')}|未知（原生无在途调用开始证据）|{full.get('complete_generations')}|{case.get('certified')}|")
    lines += ["", "取消生命周期事件和末代未完成数独立保留于analysis.json；不得当成取消调用精确数。", "",
              "全场景吞吐分母为原生起止实测时间（含清理）；全场景资源缺少初末覆盖时完整值为null，原生观测诊断仍保留。", "",
              "|全场景指标|keep_running|pause_resume|正式差值|诊断差值|", "|---|---:|---:|---:|---:|"]
    for name, pair in analysis["comparison"]["full_scene"].items():
        lines.append(f"|{name}|{pair['keep_running']}|{pair['pause_resume']}|{pair['formal_delta']}|{pair.get('diagnostic_delta')}|")
    lines += ["", f"## 固定600s（{CONCURRENCY}个初代首调用成功最大finished_s + 60s）", ""]
    for mode, case in analysis["cases"].items():
        lines.append(f"- {mode}: 窗口 `{json.dumps(case.get('window'), ensure_ascii=False)}`")
    lines += ["", "|指标|keep_running|pause_resume|正式配对差值|诊断差值|", "|---|---:|---:|---:|---:|"]
    for name, pair in analysis["comparison"]["fixed_600s"].items():
        lines.append(f"|{name}|{pair['keep_running']}|{pair['pause_resume']}|{pair['formal_delta']}|{pair['diagnostic_delta']}|")
    lines += ["", "RSS savings=常驻−暂停恢复；其余差值=暂停恢复−常驻。任一业务、安全失败或对应指标窗口无效则其正式配对值为null；诊断值不删除。",
              "RSS只连接相邻有效点，CPU以原始计数差按跨窗比例分配；IO未知不补零、整组完整量不确定为null。", "",
              "## 清理、代表采样与认证证据", ""]
    for mode, case in analysis["cases"].items():
        lines += [f"### {mode}", "", "- 前清理/周期清理（成功、失败、取消与漏过独立披露）：`" + json.dumps(case.get("cache_controls"), ensure_ascii=False) + "`",
                  "- 代表槽：`" + json.dumps(case.get("representative_selection"), ensure_ascii=False) + "`",
                  "- 代表点/周期tick/漏tick/实际间隔见analysis.json representatives；仅四个选中槽，禁止扩成总体。",
                  "- 整组IO、cache/physical/宿主辅助指标及宿主其他用户干扰说明见analysis.json。",
                  "- 认证问题："]
        lines.extend("  - " + error.replace("\n", " ") for error in case.get("errors", []))
        if not case.get("errors"):
            lines.append("  - 无")
        lines.append("")
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign", type=Path, required=True)
    args = parser.parse_args(argv)
    campaign = args.campaign.resolve()
    targets = [campaign / "analysis.json", campaign / "report.md"]
    if any(path.exists() for path in targets):
        parser.error("analysis.json/report.md已存在；不覆盖原始或已归档结果")
    if not campaign.is_dir():
        parser.error("campaign目录不存在")
    cases = {mode: analyze_case(campaign / mode) for mode in MODES}
    manifest = json.loads((campaign / "manifest.json").read_text(encoding="utf-8"))
    analysis = {"schema_version": 1, "campaign": campaign.name, "cases": cases,
                "cache_control": manifest["cache_control"],
                "comparison": comparisons(cases), "interpretation": "每模式单次描述性对比；不宣称统计显著、官方成绩或纯机制因果"}
    # Exclusive creation also protects against a concurrent writer after preflight.
    with targets[0].open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(safe(analysis), ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    with targets[1].open("x", encoding="utf-8") as stream:
        stream.write(render_report(analysis))
    print(json.dumps({mode: {"certified": case["certified"], "errors": case["errors"]} for mode, case in cases.items()}, ensure_ascii=False))
    return 0 if all(case["certified"] for case in cases.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
