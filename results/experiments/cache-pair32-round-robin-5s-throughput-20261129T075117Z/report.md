# 32槽常驻／暂停恢复：宿主定时清缓存5s

运行前宿主清缓存保持开启。每模式各一次，固定顺序先常驻后暂停恢复；只作描述性对比。
900s是实际运行时限；下列固定600s是另行定义的分析窗口，覆盖不足不缩短。

## 全场景（主比较）

|模式|运行状态|成功调用|失败调用|取消/未完成调用|完整代数|认证|
|---|---|---:|---:|---|---:|---|
|keep_running|time_limit_reached|3478|0|未知（原生无在途调用开始证据）|1067|True|
|pause_resume|time_limit_reached|3298|0|未知（原生无在途调用开始证据）|1013|True|

取消生命周期事件和末代未完成数独立保留于analysis.json；不得当成取消调用精确数。

全场景吞吐分母为原生起止实测时间（含清理）；全场景资源缺少初末覆盖时完整值为null，原生观测诊断仍保留。

|全场景指标|keep_running|pause_resume|正式差值|诊断差值|
|---|---:|---:|---:|---:|
|successful_calls|3478|3298|-180|None|
|failed_calls|0|0|0|None|
|complete_generations|1067|1013|-54|None|
|mean_latency_delta_ms|1840.089157946812|2149.06695457259|308.97779662577796|308.97779662577796|
|throughput_delta_calls_per_elapsed_s|3.854613671998612|3.6518579265690123|-0.20275574542959962|-0.20275574542959962|
|mean_rss_savings_mib|None|None|None|None|
|cpu_time_delta_s|None|None|None|None|

## 任务吞吐量（独立于工具调用吞吐）

每项任务的完整成功轮数除以本场景原生单调墙钟窗口（含启动和清理）。未认证场景仅供诊断。

|模式|任务|完整轮数|轮次/min|窗口 (s)|
|---|---|---:|---:|---:|
|keep_running|tbench-ks-solver-cpp|268|17.82|902.295|
|keep_running|gaia-audio-analysis|254|16.89|902.295|
|keep_running|intercode-sql-recovery|226|15.03|902.295|
|keep_running|tbench-data-anonymization|319|21.21|902.295|
|pause_resume|tbench-ks-solver-cpp|258|17.14|903.102|
|pause_resume|gaia-audio-analysis|235|15.61|903.102|
|pause_resume|intercode-sql-recovery|211|14.02|903.102|
|pause_resume|tbench-data-anonymization|309|20.53|903.102|

## 固定600s（32个初代首调用成功最大finished_s + 60s）

- keep_running: 窗口 `{"ready_s": 31.432077244040556, "start_s": 91.43207724404056, "end_s": 691.4320772440406, "duration_s": 600, "covered": true, "certified": true, "definition": "初代32个首调用全部成功finished_s最大值+60s开始，固定600s；绝不缩窗，不将900s当600s"}`
- pause_resume: 窗口 `{"ready_s": 30.726672321965452, "start_s": 90.72667232196545, "end_s": 690.7266723219655, "duration_s": 600, "covered": true, "certified": true, "definition": "初代32个首调用全部成功finished_s最大值+60s开始，固定600s；绝不缩窗，不将900s当600s"}`

|指标|keep_running|pause_resume|正式配对差值|诊断差值|
|---|---:|---:|---:|---:|
|mean_rss_savings_mib|25630.993880703085|13449.886447312116|12181.10743339097|12181.10743339097|
|cpu_time_delta_s|4969.186087580415|6417.2480318196785|1448.0619442392635|1448.0619442392635|
|throughput_delta_calls_per_s|3.9483333333333333|3.703333333333333|-0.2450000000000001|-0.2450000000000001|
|mean_latency_delta_ms|1846.6220138961228|2147.433631313628|300.81161741750543|300.81161741750543|

RSS savings=常驻−暂停恢复；其余差值=暂停恢复−常驻。任一业务、安全失败或对应指标窗口无效则其正式配对值为null；诊断值不删除。
RSS只连接相邻有效点，CPU以原始计数差按跨窗比例分配；IO未知不补零、整组完整量不确定为null。

## 清理、代表采样与认证证据

### keep_running

- 前清理/周期清理（成功、失败、取消与漏过独立披露）：`{"native_periodic": {"policy": {"host_periodic_enabled": true, "host_periodic_interval_s": 5.0, "host_pre_run_enabled": true}, "events": 180, "errors": 0, "host_executions": 180, "periodic_executions": 180, "pre_run_executions": 0, "periodic_started_s": 0.06287929700920358, "periodic_missed_intervals": 0}, "native_pre_run": {"phase": "before_run", "status": "completed", "policy": {"host_periodic_enabled": true, "host_periodic_interval_s": 5.0, "host_pre_run_enabled": true}, "events": 1, "errors": 0, "host_executions": 1, "periodic_executions": 0, "pre_run_executions": 1, "periodic_started_s": null, "periodic_missed_intervals": 0}, "before_run": {"events": 1, "success": 1, "failure": 0, "cancelled": 0, "actual_start_interval_s": {"n": 0, "mean": null, "min": null, "max": null, "p50": null, "p95": null}, "duration_s": {"n": 1, "mean": 0.3170987879857421, "min": 0.3170987879857421, "max": 0.3170987879857421, "p50": 0.3170987879857421, "p95": 0.3170987879857421}}, "periodic": {"events": 180, "success": 180, "failure": 0, "cancelled": 0, "actual_start_interval_s": {"n": 179, "mean": 5.000005660737298, "min": 4.9980663870228454, "max": 5.00189275800949, "p50": 4.999974926991854, "p95": 5.0013428525882775}, "duration_s": {"n": 180, "mean": 1.064578063764687, "min": 0.19084308302262798, "max": 2.285864625009708, "p50": 1.0132449119992089, "p95": 1.7474829010985553}, "missed": 0}}`
- 代表槽：`{"mode": "periodic+lifecycle", "periodic": true, "interval_s": 0.1, "frequency_hz": 10.0, "selection": "one_fixed_slot_per_task_and_mode", "seed": 0, "representative_slots": {"gaia-audio-analysis": 14, "intercode-sql-recovery": 22, "tbench-data-anonymization": 24, "tbench-ks-solver-cpp": 4}, "timestamps": "actual counter observation time", "rss_integral": "sparse trapezoidal estimate; unknown coverage remains unknown"}`
- 代表点/周期tick/漏tick/实际间隔见analysis.json representatives；仅四个选中槽，禁止扩成总体。
- 整组IO、cache/physical/宿主辅助指标及宿主其他用户干扰说明见analysis.json。
- 认证问题：
  - 无

### pause_resume

- 前清理/周期清理（成功、失败、取消与漏过独立披露）：`{"native_periodic": {"policy": {"host_periodic_enabled": true, "host_periodic_interval_s": 5.0, "host_pre_run_enabled": true}, "events": 53, "errors": 0, "host_executions": 53, "periodic_executions": 53, "pre_run_executions": 0, "periodic_started_s": 0.057734552945476025, "periodic_missed_intervals": 126}, "native_pre_run": {"phase": "before_run", "status": "completed", "policy": {"host_periodic_enabled": true, "host_periodic_interval_s": 5.0, "host_pre_run_enabled": true}, "events": 1, "errors": 0, "host_executions": 1, "periodic_executions": 0, "pre_run_executions": 1, "periodic_started_s": null, "periodic_missed_intervals": 0}, "before_run": {"events": 1, "success": 1, "failure": 0, "cancelled": 0, "actual_start_interval_s": {"n": 0, "mean": null, "min": null, "max": null, "p50": null, "p95": null}, "duration_s": {"n": 1, "mean": 0.11872633802704513, "min": 0.11872633802704513, "max": 0.11872633802704513, "p50": 0.11872633802704513, "p95": 0.11872633802704513}}, "periodic": {"events": 53, "success": 52, "failure": 0, "cancelled": 1, "actual_start_interval_s": {"n": 52, "mean": 17.115377241249707, "min": 4.999447213020176, "max": 25.000335592019837, "p50": 15.001632909465116, "p95": 25.00002270026016}, "duration_s": {"n": 53, "mean": 14.429855910639438, "min": 0.8435553179588169, "max": 22.7321258209995, "p50": 14.561355695012026, "p95": 20.569694623583928}, "missed": 126}}`
- 代表槽：`{"mode": "periodic+lifecycle", "periodic": true, "interval_s": 0.1, "frequency_hz": 10.0, "selection": "one_fixed_slot_per_task_and_mode", "seed": 0, "representative_slots": {"gaia-audio-analysis": 14, "intercode-sql-recovery": 22, "tbench-data-anonymization": 24, "tbench-ks-solver-cpp": 4}, "timestamps": "actual counter observation time", "rss_integral": "sparse trapezoidal estimate; unknown coverage remains unknown"}`
- 代表点/周期tick/漏tick/实际间隔见analysis.json representatives；仅四个选中槽，禁止扩成总体。
- 整组IO、cache/physical/宿主辅助指标及宿主其他用户干扰说明见analysis.json。
- 认证问题：
  - 无

