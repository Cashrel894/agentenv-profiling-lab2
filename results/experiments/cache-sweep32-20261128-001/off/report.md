# 32槽常驻／暂停恢复：宿主定时清缓存禁用

运行前宿主清缓存保持开启。每模式各一次，固定顺序先常驻后暂停恢复；只作描述性对比。
900s是实际运行时限；下列固定600s是另行定义的分析窗口，覆盖不足不缩短。

## 全场景（主比较）

|模式|运行状态|成功调用|失败调用|取消/未完成调用|完整代数|认证|
|---|---|---:|---:|---|---:|---|
|keep_running|time_limit_reached|3584|0|未知（原生无在途调用开始证据）|1100|True|
|pause_resume|time_limit_reached|3402|0|未知（原生无在途调用开始证据）|1043|True|

取消生命周期事件和末代未完成数独立保留于analysis.json；不得当成取消调用精确数。

全场景吞吐分母为原生起止实测时间（含清理）；全场景资源缺少初末覆盖时完整值为null，原生观测诊断仍保留。

|全场景指标|keep_running|pause_resume|正式差值|诊断差值|
|---|---:|---:|---:|---:|
|successful_calls|3584|3402|-182|None|
|failed_calls|0|0|0|None|
|complete_generations|1100|1043|-57|None|
|mean_latency_delta_ms|1672.000078504709|2043.1630797626276|371.1630012579185|371.1630012579185|
|throughput_delta_calls_per_elapsed_s|3.9782196602778677|3.772534167457715|-0.20568549282015258|-0.20568549282015258|
|mean_rss_savings_mib|None|None|None|None|
|cpu_time_delta_s|None|None|None|None|

## 固定600s（32个初代首调用成功最大finished_s + 60s）

- keep_running: 窗口 `{"ready_s": 3.1719631290179677, "start_s": 63.17196312901797, "end_s": 663.171963129018, "duration_s": 600, "covered": true, "certified": true, "definition": "初代32个首调用全部成功finished_s最大值+60s开始，固定600s；绝不缩窗，不将900s当600s"}`
- pause_resume: 窗口 `{"ready_s": 3.0186114360112697, "start_s": 63.01861143601127, "end_s": 663.0186114360113, "duration_s": 600, "covered": true, "certified": true, "definition": "初代32个首调用全部成功finished_s最大值+60s开始，固定600s；绝不缩窗，不将900s当600s"}`

|指标|keep_running|pause_resume|正式配对差值|诊断差值|
|---|---:|---:|---:|---:|
|mean_rss_savings_mib|24722.847365134916|13237.022991090373|11485.824374044543|11485.824374044543|
|cpu_time_delta_s|4549.235752635979|6483.747128036819|1934.5113754008398|1934.5113754008398|
|throughput_delta_calls_per_s|4.003333333333333|3.765|-0.23833333333333284|-0.23833333333333284|
|mean_latency_delta_ms|1666.9554599455296|2043.614393005035|376.65893305950544|376.65893305950544|

RSS savings=常驻−暂停恢复；其余差值=暂停恢复−常驻。任一业务、安全失败或对应指标窗口无效则其正式配对值为null；诊断值不删除。
RSS只连接相邻有效点，CPU以原始计数差按跨窗比例分配；IO未知不补零、整组完整量不确定为null。

## 清理、代表采样与认证证据

### keep_running

- 前清理/周期清理（成功、失败、取消与漏过独立披露）：`{"native_periodic": {}, "native_pre_run": {"phase": "before_run", "status": "completed", "policy": {"host_periodic_enabled": false, "host_periodic_interval_s": 30.0, "host_pre_run_enabled": true}, "events": 1, "errors": 0, "host_executions": 1, "periodic_executions": 0, "pre_run_executions": 1, "periodic_started_s": null, "periodic_missed_intervals": 0}, "before_run": {"events": 1, "success": 1, "failure": 0, "cancelled": 0, "actual_start_interval_s": {"n": 0, "mean": null, "min": null, "max": null, "p50": null, "p95": null}, "duration_s": {"n": 1, "mean": 0.2899355480039958, "min": 0.2899355480039958, "max": 0.2899355480039958, "p50": 0.2899355480039958, "p95": 0.2899355480039958}}, "periodic": {"events": 0, "success": 0, "failure": 0, "cancelled": 0, "actual_start_interval_s": {"n": 0, "mean": null, "min": null, "max": null, "p50": null, "p95": null}, "duration_s": {"n": 0, "mean": null, "min": null, "max": null, "p50": null, "p95": null}, "missed": 0}}`
- 代表槽：`{"mode": "periodic+lifecycle", "periodic": true, "interval_s": 1.0, "frequency_hz": 1.0, "selection": "one_fixed_slot_per_task_and_mode", "seed": 0, "representative_slots": {"gaia-audio-analysis": 14, "intercode-sql-recovery": 22, "tbench-data-anonymization": 24, "tbench-ks-solver-cpp": 4}, "timestamps": "actual counter observation time", "rss_integral": "sparse trapezoidal estimate; unknown coverage remains unknown"}`
- 代表点/周期tick/漏tick/实际间隔见analysis.json representatives；仅四个选中槽，禁止扩成总体。
- 整组IO、cache/physical/宿主辅助指标及宿主其他用户干扰说明见analysis.json。
- 认证问题：
  - 无

### pause_resume

- 前清理/周期清理（成功、失败、取消与漏过独立披露）：`{"native_periodic": {}, "native_pre_run": {"phase": "before_run", "status": "completed", "policy": {"host_periodic_enabled": false, "host_periodic_interval_s": 30.0, "host_pre_run_enabled": true}, "events": 1, "errors": 0, "host_executions": 1, "periodic_executions": 0, "pre_run_executions": 1, "periodic_started_s": null, "periodic_missed_intervals": 0}, "before_run": {"events": 1, "success": 1, "failure": 0, "cancelled": 0, "actual_start_interval_s": {"n": 0, "mean": null, "min": null, "max": null, "p50": null, "p95": null}, "duration_s": {"n": 1, "mean": 0.24896385899046436, "min": 0.24896385899046436, "max": 0.24896385899046436, "p50": 0.24896385899046436, "p95": 0.24896385899046436}}, "periodic": {"events": 0, "success": 0, "failure": 0, "cancelled": 0, "actual_start_interval_s": {"n": 0, "mean": null, "min": null, "max": null, "p50": null, "p95": null}, "duration_s": {"n": 0, "mean": null, "min": null, "max": null, "p50": null, "p95": null}, "missed": 0}}`
- 代表槽：`{"mode": "periodic+lifecycle", "periodic": true, "interval_s": 1.0, "frequency_hz": 1.0, "selection": "one_fixed_slot_per_task_and_mode", "seed": 0, "representative_slots": {"gaia-audio-analysis": 14, "intercode-sql-recovery": 22, "tbench-data-anonymization": 24, "tbench-ks-solver-cpp": 4}, "timestamps": "actual counter observation time", "rss_integral": "sparse trapezoidal estimate; unknown coverage remains unknown"}`
- 代表点/周期tick/漏tick/实际间隔见analysis.json representatives；仅四个选中槽，禁止扩成总体。
- 整组IO、cache/physical/宿主辅助指标及宿主其他用户干扰说明见analysis.json。
- 认证问题：
  - 无

