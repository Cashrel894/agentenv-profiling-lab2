# 32槽常驻／暂停恢复：宿主定时清缓存10s

运行前宿主清缓存保持开启。每模式各一次，固定顺序先常驻后暂停恢复；只作描述性对比。
900s是实际运行时限；下列固定600s是另行定义的分析窗口，覆盖不足不缩短。

## 全场景（主比较）

|模式|运行状态|成功调用|失败调用|取消/未完成调用|完整代数|认证|
|---|---|---:|---:|---|---:|---|
|keep_running|time_limit_reached|3595|0|未知（原生无在途调用开始证据）|1102|True|
|pause_resume|time_limit_reached|3363|0|未知（原生无在途调用开始证据）|1034|True|

取消生命周期事件和末代未完成数独立保留于analysis.json；不得当成取消调用精确数。

全场景吞吐分母为原生起止实测时间（含清理）；全场景资源缺少初末覆盖时完整值为null，原生观测诊断仍保留。

|全场景指标|keep_running|pause_resume|正式差值|诊断差值|
|---|---:|---:|---:|---:|
|successful_calls|3595|3363|-232|None|
|failed_calls|0|0|0|None|
|complete_generations|1102|1034|-68|None|
|mean_latency_delta_ms|1774.483372252028|2085.224211563358|310.7408393113301|310.7408393113301|
|throughput_delta_calls_per_elapsed_s|3.987509527374815|3.7264473031280354|-0.2610622242467797|-0.2610622242467797|
|mean_rss_savings_mib|None|None|None|None|
|cpu_time_delta_s|None|None|None|None|

## 固定600s（32个初代首调用成功最大finished_s + 60s）

- keep_running: 窗口 `{"ready_s": 3.142401488003088, "start_s": 63.14240148800309, "end_s": 663.1424014880031, "duration_s": 600, "covered": true, "certified": true, "definition": "初代32个首调用全部成功finished_s最大值+60s开始，固定600s；绝不缩窗，不将900s当600s"}`
- pause_resume: 窗口 `{"ready_s": 3.057930356997531, "start_s": 63.05793035699753, "end_s": 663.0579303569975, "duration_s": 600, "covered": true, "certified": true, "definition": "初代32个首调用全部成功finished_s最大值+60s开始，固定600s；绝不缩窗，不将900s当600s"}`

|指标|keep_running|pause_resume|正式配对差值|诊断差值|
|---|---:|---:|---:|---:|
|mean_rss_savings_mib|25247.886428993428|13068.639469630227|12179.246959363201|12179.246959363201|
|cpu_time_delta_s|4858.61193366358|6429.2315416057|1570.6196079421197|1570.6196079421197|
|throughput_delta_calls_per_s|4.028333333333333|3.7283333333333335|-0.2999999999999998|-0.2999999999999998|
|mean_latency_delta_ms|1778.539691014389|2088.3463402577813|309.80664924339226|309.80664924339226|

RSS savings=常驻−暂停恢复；其余差值=暂停恢复−常驻。任一业务、安全失败或对应指标窗口无效则其正式配对值为null；诊断值不删除。
RSS只连接相邻有效点，CPU以原始计数差按跨窗比例分配；IO未知不补零、整组完整量不确定为null。

## 清理、代表采样与认证证据

### keep_running

- 前清理/周期清理（成功、失败、取消与漏过独立披露）：`{"native_periodic": {"policy": {"host_periodic_enabled": true, "host_periodic_interval_s": 10.0, "host_pre_run_enabled": true}, "events": 90, "errors": 0, "host_executions": 90, "periodic_executions": 90, "pre_run_executions": 0, "periodic_started_s": 0.0611551670008339, "periodic_missed_intervals": 0}, "native_pre_run": {"phase": "before_run", "status": "completed", "policy": {"host_periodic_enabled": true, "host_periodic_interval_s": 10.0, "host_pre_run_enabled": true}, "events": 1, "errors": 0, "host_executions": 1, "periodic_executions": 0, "pre_run_executions": 1, "periodic_started_s": null, "periodic_missed_intervals": 0}, "before_run": {"events": 1, "success": 1, "failure": 0, "cancelled": 0, "actual_start_interval_s": {"n": 0, "mean": null, "min": null, "max": null, "p50": null, "p95": null}, "duration_s": {"n": 1, "mean": 0.14397364898468368, "min": 0.14397364898468368, "max": 0.14397364898468368, "p50": 0.14397364898468368, "p95": 0.14397364898468368}}, "periodic": {"events": 90, "success": 90, "failure": 0, "cancelled": 0, "actual_start_interval_s": {"n": 89, "mean": 9.99999630194402, "min": 9.998644431005232, "max": 10.001542287995107, "p50": 10.000013521988876, "p95": 10.00087504759431}, "duration_s": {"n": 90, "mean": 1.3671597570885852, "min": 0.48921931302174926, "max": 2.6080242749885656, "p50": 1.3478191494941711, "p95": 2.104619541295688}, "missed": 0}}`
- 代表槽：`{"mode": "periodic+lifecycle", "periodic": true, "interval_s": 1.0, "frequency_hz": 1.0, "selection": "one_fixed_slot_per_task_and_mode", "seed": 0, "representative_slots": {"gaia-audio-analysis": 14, "intercode-sql-recovery": 22, "tbench-data-anonymization": 24, "tbench-ks-solver-cpp": 4}, "timestamps": "actual counter observation time", "rss_integral": "sparse trapezoidal estimate; unknown coverage remains unknown"}`
- 代表点/周期tick/漏tick/实际间隔见analysis.json representatives；仅四个选中槽，禁止扩成总体。
- 整组IO、cache/physical/宿主辅助指标及宿主其他用户干扰说明见analysis.json。
- 认证问题：
  - 无

### pause_resume

- 前清理/周期清理（成功、失败、取消与漏过独立披露）：`{"native_periodic": {"policy": {"host_periodic_enabled": true, "host_periodic_interval_s": 10.0, "host_pre_run_enabled": true}, "events": 45, "errors": 0, "host_executions": 45, "periodic_executions": 45, "pre_run_executions": 0, "periodic_started_s": 0.06009718499262817, "periodic_missed_intervals": 45}, "native_pre_run": {"phase": "before_run", "status": "completed", "policy": {"host_periodic_enabled": true, "host_periodic_interval_s": 10.0, "host_pre_run_enabled": true}, "events": 1, "errors": 0, "host_executions": 1, "periodic_executions": 0, "pre_run_executions": 1, "periodic_started_s": null, "periodic_missed_intervals": 0}, "before_run": {"events": 1, "success": 1, "failure": 0, "cancelled": 0, "actual_start_interval_s": {"n": 0, "mean": null, "min": null, "max": null, "p50": null, "p95": null}, "duration_s": {"n": 1, "mean": 0.09403101800126024, "min": 0.09403101800126024, "max": 0.09403101800126024, "p50": 0.09403101800126024, "p95": 0.09403101800126024}}, "periodic": {"events": 45, "success": 45, "failure": 0, "cancelled": 0, "actual_start_interval_s": {"n": 44, "mean": 20.000012626409113, "min": 19.998557814978994, "max": 20.001671527017606, "p50": 19.99991711298935, "p95": 20.001303225352604}, "duration_s": {"n": 45, "mean": 14.304512280868625, "min": 10.204932357009966, "max": 19.121165782009484, "p50": 13.820733161002863, "p95": 18.782289586012485}, "missed": 45}}`
- 代表槽：`{"mode": "periodic+lifecycle", "periodic": true, "interval_s": 1.0, "frequency_hz": 1.0, "selection": "one_fixed_slot_per_task_and_mode", "seed": 0, "representative_slots": {"gaia-audio-analysis": 14, "intercode-sql-recovery": 22, "tbench-data-anonymization": 24, "tbench-ks-solver-cpp": 4}, "timestamps": "actual counter observation time", "rss_integral": "sparse trapezoidal estimate; unknown coverage remains unknown"}`
- 代表点/周期tick/漏tick/实际间隔见analysis.json representatives；仅四个选中槽，禁止扩成总体。
- 整组IO、cache/physical/宿主辅助指标及宿主其他用户干扰说明见analysis.json。
- 认证问题：
  - 无

