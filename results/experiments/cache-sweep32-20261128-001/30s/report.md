# 32槽常驻／暂停恢复：宿主定时清缓存30s

运行前宿主清缓存保持开启。每模式各一次，固定顺序先常驻后暂停恢复；只作描述性对比。
900s是实际运行时限；下列固定600s是另行定义的分析窗口，覆盖不足不缩短。

## 全场景（主比较）

|模式|运行状态|成功调用|失败调用|取消/未完成调用|完整代数|认证|
|---|---|---:|---:|---|---:|---|
|keep_running|time_limit_reached|3575|0|未知（原生无在途调用开始证据）|1097|True|
|pause_resume|time_limit_reached|3354|0|未知（原生无在途调用开始证据）|1028|True|

取消生命周期事件和末代未完成数独立保留于analysis.json；不得当成取消调用精确数。

全场景吞吐分母为原生起止实测时间（含清理）；全场景资源缺少初末覆盖时完整值为null，原生观测诊断仍保留。

|全场景指标|keep_running|pause_resume|正式差值|诊断差值|
|---|---:|---:|---:|---:|
|successful_calls|3575|3354|-221|None|
|failed_calls|0|0|0|None|
|complete_generations|1097|1028|-69|None|
|mean_latency_delta_ms|1694.5065634971372|2132.0624282817553|437.55586478461805|437.55586478461805|
|throughput_delta_calls_per_elapsed_s|3.9654008515573547|3.713179708962591|-0.2522211425947636|-0.2522211425947636|
|mean_rss_savings_mib|None|None|None|None|
|cpu_time_delta_s|None|None|None|None|

## 固定600s（32个初代首调用成功最大finished_s + 60s）

- keep_running: 窗口 `{"ready_s": 2.9516783069993835, "start_s": 62.95167830699938, "end_s": 662.9516783069994, "duration_s": 600, "covered": true, "certified": true, "definition": "初代32个首调用全部成功finished_s最大值+60s开始，固定600s；绝不缩窗，不将900s当600s"}`
- pause_resume: 窗口 `{"ready_s": 3.062807481997879, "start_s": 63.06280748199788, "end_s": 663.0628074819979, "duration_s": 600, "covered": true, "certified": true, "definition": "初代32个首调用全部成功finished_s最大值+60s开始，固定600s；绝不缩窗，不将900s当600s"}`

|指标|keep_running|pause_resume|正式配对差值|诊断差值|
|---|---:|---:|---:|---:|
|mean_rss_savings_mib|24562.50547245924|13840.397470678654|10722.108001780587|10722.108001780587|
|cpu_time_delta_s|4535.532503620597|6519.659905860451|1984.1274022398538|1984.1274022398538|
|throughput_delta_calls_per_s|3.941666666666667|3.7133333333333334|-0.2283333333333335|-0.2283333333333335|
|mean_latency_delta_ms|1694.74274858126|2135.1755209137727|440.43277233251274|440.43277233251274|

RSS savings=常驻−暂停恢复；其余差值=暂停恢复−常驻。任一业务、安全失败或对应指标窗口无效则其正式配对值为null；诊断值不删除。
RSS只连接相邻有效点，CPU以原始计数差按跨窗比例分配；IO未知不补零、整组完整量不确定为null。

## 清理、代表采样与认证证据

### keep_running

- 前清理/周期清理（成功、失败、取消与漏过独立披露）：`{"native_periodic": {"policy": {"host_periodic_enabled": true, "host_periodic_interval_s": 30.0, "host_pre_run_enabled": true}, "events": 30, "errors": 0, "host_executions": 30, "periodic_executions": 30, "pre_run_executions": 0, "periodic_started_s": 0.05322879500454292, "periodic_missed_intervals": 0}, "native_pre_run": {"phase": "before_run", "status": "completed", "policy": {"host_periodic_enabled": true, "host_periodic_interval_s": 30.0, "host_pre_run_enabled": true}, "events": 1, "errors": 0, "host_executions": 1, "periodic_executions": 0, "pre_run_executions": 1, "periodic_started_s": null, "periodic_missed_intervals": 0}, "before_run": {"events": 1, "success": 1, "failure": 0, "cancelled": 0, "actual_start_interval_s": {"n": 0, "mean": null, "min": null, "max": null, "p50": null, "p95": null}, "duration_s": {"n": 1, "mean": 0.15413568800431676, "min": 0.15413568800431676, "max": 0.15413568800431676, "p50": 0.15413568800431676, "p95": 0.15413568800431676}}, "periodic": {"events": 30, "success": 30, "failure": 0, "cancelled": 0, "actual_start_interval_s": {"n": 29, "mean": 30.000003101689547, "min": 29.99833948200103, "max": 30.001119705004385, "p50": 29.999955030012643, "p95": 30.0008825308003}, "duration_s": {"n": 30, "mean": 1.6784126017349383, "min": 0.7696363599970937, "max": 2.6753482059866656, "p50": 1.6162287365004886, "p95": 2.384544458550226}, "missed": 0}}`
- 代表槽：`{"mode": "periodic+lifecycle", "periodic": true, "interval_s": 1.0, "frequency_hz": 1.0, "selection": "one_fixed_slot_per_task_and_mode", "seed": 0, "representative_slots": {"gaia-audio-analysis": 14, "intercode-sql-recovery": 22, "tbench-data-anonymization": 24, "tbench-ks-solver-cpp": 4}, "timestamps": "actual counter observation time", "rss_integral": "sparse trapezoidal estimate; unknown coverage remains unknown"}`
- 代表点/周期tick/漏tick/实际间隔见analysis.json representatives；仅四个选中槽，禁止扩成总体。
- 整组IO、cache/physical/宿主辅助指标及宿主其他用户干扰说明见analysis.json。
- 认证问题：
  - 无

### pause_resume

- 前清理/周期清理（成功、失败、取消与漏过独立披露）：`{"native_periodic": {"policy": {"host_periodic_enabled": true, "host_periodic_interval_s": 30.0, "host_pre_run_enabled": true}, "events": 30, "errors": 0, "host_executions": 30, "periodic_executions": 30, "pre_run_executions": 0, "periodic_started_s": 0.05414603400276974, "periodic_missed_intervals": 0}, "native_pre_run": {"phase": "before_run", "status": "completed", "policy": {"host_periodic_enabled": true, "host_periodic_interval_s": 30.0, "host_pre_run_enabled": true}, "events": 1, "errors": 0, "host_executions": 1, "periodic_executions": 0, "pre_run_executions": 1, "periodic_started_s": null, "periodic_missed_intervals": 0}, "before_run": {"events": 1, "success": 1, "failure": 0, "cancelled": 0, "actual_start_interval_s": {"n": 0, "mean": null, "min": null, "max": null, "p50": null, "p95": null}, "duration_s": {"n": 1, "mean": 0.09743003500625491, "min": 0.09743003500625491, "max": 0.09743003500625491, "p50": 0.09743003500625491, "p95": 0.09743003500625491}}, "periodic": {"events": 30, "success": 30, "failure": 0, "cancelled": 0, "actual_start_interval_s": {"n": 29, "mean": 30.000003195827393, "min": 29.998505398019915, "max": 30.001435429992853, "p50": 30.000132685003337, "p95": 30.00118450758746}, "duration_s": {"n": 30, "mean": 14.189603227037393, "min": 2.694353046012111, "max": 21.11131635901984, "p50": 14.184306828989065, "p95": 19.461128246590665}, "missed": 0}}`
- 代表槽：`{"mode": "periodic+lifecycle", "periodic": true, "interval_s": 1.0, "frequency_hz": 1.0, "selection": "one_fixed_slot_per_task_and_mode", "seed": 0, "representative_slots": {"gaia-audio-analysis": 14, "intercode-sql-recovery": 22, "tbench-data-anonymization": 24, "tbench-ks-solver-cpp": 4}, "timestamps": "actual counter observation time", "rss_integral": "sparse trapezoidal estimate; unknown coverage remains unknown"}`
- 代表点/周期tick/漏tick/实际间隔见analysis.json representatives；仅四个选中槽，禁止扩成总体。
- 整组IO、cache/physical/宿主辅助指标及宿主其他用户干扰说明见analysis.json。
- 认证问题：
  - 无

