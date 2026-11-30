# 64槽常驻／暂停恢复：宿主定时清缓存5s

运行前宿主清缓存保持开启。每模式各一次，固定顺序先常驻后暂停恢复；只作描述性对比。
900s是实际运行时限；下列固定600s是另行定义的分析窗口，覆盖不足不缩短。

## 全场景（主比较）

|模式|运行状态|成功调用|失败调用|取消/未完成调用|完整代数|认证|
|---|---|---:|---:|---|---:|---|
|keep_running|time_limit_reached|6751|0|未知（原生无在途调用开始证据）|2068|True|
|pause_resume|time_limit_reached|5051|0|未知（原生无在途调用开始证据）|1522|True|

取消生命周期事件和末代未完成数独立保留于analysis.json；不得当成取消调用精确数。

全场景吞吐分母为原生起止实测时间（含清理）；全场景资源缺少初末覆盖时完整值为null，原生观测诊断仍保留。

|全场景指标|keep_running|pause_resume|正式差值|诊断差值|
|---|---:|---:|---:|---:|
|successful_calls|6751|5051|-1700|None|
|failed_calls|0|0|0|None|
|complete_generations|2068|1522|-546|None|
|mean_latency_delta_ms|1869.3436876182013|4487.368432897583|2618.024745279382|2618.024745279382|
|throughput_delta_calls_per_elapsed_s|7.479932786793151|5.574923007813322|-1.9050097789798297|-1.9050097789798297|
|mean_rss_savings_mib|None|None|None|None|
|cpu_time_delta_s|None|None|None|None|

## 任务吞吐量（独立于工具调用吞吐）

每项任务的完整成功轮数除以本场景原生单调墙钟窗口（含启动和清理）。未认证场景仅供诊断。

|模式|任务|完整轮数|轮次/min|窗口 (s)|
|---|---|---:|---:|---:|
|keep_running|tbench-ks-solver-cpp|504|33.51|902.548|
|keep_running|gaia-audio-analysis|489|32.51|902.548|
|keep_running|intercode-sql-recovery|452|30.05|902.548|
|keep_running|tbench-data-anonymization|623|41.42|902.548|
|pause_resume|tbench-ks-solver-cpp|286|18.94|906.022|
|pause_resume|gaia-audio-analysis|254|16.82|906.022|
|pause_resume|intercode-sql-recovery|390|25.83|906.022|
|pause_resume|tbench-data-anonymization|592|39.20|906.022|

## 固定600s（64个初代首调用成功最大finished_s + 60s）

- keep_running: 窗口 `{"ready_s": 60.563156281015836, "start_s": 120.56315628101584, "end_s": 720.5631562810158, "duration_s": 600, "covered": true, "certified": true, "definition": "初代64个首调用全部成功finished_s最大值+60s开始，固定600s；绝不缩窗，不将900s当600s"}`
- pause_resume: 窗口 `{"ready_s": 59.88994703197386, "start_s": 119.88994703197386, "end_s": 719.8899470319739, "duration_s": 600, "covered": true, "certified": true, "definition": "初代64个首调用全部成功finished_s最大值+60s开始，固定600s；绝不缩窗，不将900s当600s"}`

|指标|keep_running|pause_resume|正式配对差值|诊断差值|
|---|---:|---:|---:|---:|
|mean_rss_savings_mib|50189.390722203476|65360.71149339316|-15171.320771189683|-15171.320771189683|
|cpu_time_delta_s|10063.020242112325|9396.862131183285|-666.15811092904|-666.15811092904|
|throughput_delta_calls_per_s|7.745|5.738333333333333|-2.006666666666667|-2.006666666666667|
|mean_latency_delta_ms|1872.1515591824784|4651.188935429702|2779.0373762472236|2779.0373762472236|

RSS savings=常驻−暂停恢复；其余差值=暂停恢复−常驻。任一业务、安全失败或对应指标窗口无效则其正式配对值为null；诊断值不删除。
RSS只连接相邻有效点，CPU以原始计数差按跨窗比例分配；IO未知不补零、整组完整量不确定为null。

## 清理、代表采样与认证证据

### keep_running

- 前清理/周期清理（成功、失败、取消与漏过独立披露）：`{"native_periodic": {"policy": {"host_periodic_enabled": true, "host_periodic_interval_s": 5.0, "host_pre_run_enabled": true}, "events": 180, "errors": 0, "host_executions": 180, "periodic_executions": 180, "pre_run_executions": 0, "periodic_started_s": 0.05587992299115285, "periodic_missed_intervals": 0}, "native_pre_run": {"phase": "before_run", "status": "completed", "policy": {"host_periodic_enabled": true, "host_periodic_interval_s": 5.0, "host_pre_run_enabled": true}, "events": 1, "errors": 0, "host_executions": 1, "periodic_executions": 0, "pre_run_executions": 1, "periodic_started_s": null, "periodic_missed_intervals": 0}, "before_run": {"events": 1, "success": 1, "failure": 0, "cancelled": 0, "actual_start_interval_s": {"n": 0, "mean": null, "min": null, "max": null, "p50": null, "p95": null}, "duration_s": {"n": 1, "mean": 0.42788217100314796, "min": 0.42788217100314796, "max": 0.42788217100314796, "p50": 0.42788217100314796, "p95": 0.42788217100314796}}, "periodic": {"events": 180, "success": 180, "failure": 0, "cancelled": 0, "actual_start_interval_s": {"n": 179, "mean": 4.999995549189905, "min": 4.998795254970901, "max": 5.00127126602456, "p50": 4.999976381950546, "p95": 5.000699133996386}, "duration_s": {"n": 180, "mean": 1.733777384215177, "min": 0.21936463902238756, "max": 3.977511005010456, "p50": 1.7425591780047398, "p95": 2.591427893107175}, "missed": 0}}`
- 代表槽：`{"mode": "periodic+lifecycle", "periodic": true, "interval_s": 0.1, "frequency_hz": 10.0, "selection": "one_fixed_slot_per_task_and_mode", "seed": 0, "representative_slots": {"gaia-audio-analysis": 28, "intercode-sql-recovery": 45, "tbench-data-anonymization": 49, "tbench-ks-solver-cpp": 8}, "timestamps": "actual counter observation time", "rss_integral": "sparse trapezoidal estimate; unknown coverage remains unknown"}`
- 代表点/周期tick/漏tick/实际间隔见analysis.json representatives；仅四个选中槽，禁止扩成总体。
- 整组IO、cache/physical/宿主辅助指标及宿主其他用户干扰说明见analysis.json。
- 认证问题：
  - 无

### pause_resume

- 前清理/周期清理（成功、失败、取消与漏过独立披露）：`{"native_periodic": {"policy": {"host_periodic_enabled": true, "host_periodic_interval_s": 5.0, "host_pre_run_enabled": true}, "events": 34, "errors": 0, "host_executions": 34, "periodic_executions": 34, "pre_run_executions": 0, "periodic_started_s": 0.054382410016842186, "periodic_missed_intervals": 147}, "native_pre_run": {"phase": "before_run", "status": "completed", "policy": {"host_periodic_enabled": true, "host_periodic_interval_s": 5.0, "host_pre_run_enabled": true}, "events": 1, "errors": 0, "host_executions": 1, "periodic_executions": 0, "pre_run_executions": 1, "periodic_started_s": null, "periodic_missed_intervals": 0}, "before_run": {"events": 1, "success": 1, "failure": 0, "cancelled": 0, "actual_start_interval_s": {"n": 0, "mean": null, "min": null, "max": null, "p50": null, "p95": null}, "duration_s": {"n": 1, "mean": 0.1540126180043444, "min": 0.1540126180043444, "max": 0.1540126180043444, "p50": 0.1540126180043444, "p95": 0.1540126180043444}}, "periodic": {"events": 34, "success": 34, "failure": 0, "cancelled": 0, "actual_start_interval_s": {"n": 33, "mean": 26.818178511817347, "min": 4.998999702045694, "max": 40.000200239999685, "p50": 29.999197752971668, "p95": 37.00051119941053}, "duration_s": {"n": 34, "mean": 23.723085002877806, "min": 0.8272064169868827, "max": 36.638814072997775, "p50": 25.509297607990447, "p95": 33.90174849651812}, "missed": 147}}`
- 代表槽：`{"mode": "periodic+lifecycle", "periodic": true, "interval_s": 0.1, "frequency_hz": 10.0, "selection": "one_fixed_slot_per_task_and_mode", "seed": 0, "representative_slots": {"gaia-audio-analysis": 28, "intercode-sql-recovery": 45, "tbench-data-anonymization": 49, "tbench-ks-solver-cpp": 8}, "timestamps": "actual counter observation time", "rss_integral": "sparse trapezoidal estimate; unknown coverage remains unknown"}`
- 代表点/周期tick/漏tick/实际间隔见analysis.json representatives；仅四个选中槽，禁止扩成总体。
- 整组IO、cache/physical/宿主辅助指标及宿主其他用户干扰说明见analysis.json。
- 认证问题：
  - 无

