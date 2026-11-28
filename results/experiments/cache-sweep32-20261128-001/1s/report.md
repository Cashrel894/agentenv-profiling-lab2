# 32槽常驻／暂停恢复：宿主定时清缓存1s

运行前宿主清缓存保持开启。每模式各一次，固定顺序先常驻后暂停恢复；只作描述性对比。
900s是实际运行时限；下列固定600s是另行定义的分析窗口，覆盖不足不缩短。

## 全场景（主比较）

|模式|运行状态|成功调用|失败调用|取消/未完成调用|完整代数|认证|
|---|---|---:|---:|---|---:|---|
|keep_running|time_limit_reached|3430|0|未知（原生无在途调用开始证据）|1048|True|
|pause_resume|time_limit_reached|3320|0|未知（原生无在途调用开始证据）|1020|True|

取消生命周期事件和末代未完成数独立保留于analysis.json；不得当成取消调用精确数。

全场景吞吐分母为原生起止实测时间（含清理）；全场景资源缺少初末覆盖时完整值为null，原生观测诊断仍保留。

|全场景指标|keep_running|pause_resume|正式差值|诊断差值|
|---|---:|---:|---:|---:|
|successful_calls|3430|3320|-110|None|
|failed_calls|0|0|0|None|
|complete_generations|1048|1020|-28|None|
|mean_latency_delta_ms|2055.8988513843733|2139.8506290267756|83.95177764240225|83.95177764240225|
|throughput_delta_calls_per_elapsed_s|3.8043967102217033|3.670896308775771|-0.13350040144593223|-0.13350040144593223|
|mean_rss_savings_mib|None|None|None|None|
|cpu_time_delta_s|None|None|None|None|

## 固定600s（32个初代首调用成功最大finished_s + 60s）

- keep_running: 窗口 `{"ready_s": 3.0136125680000987, "start_s": 63.0136125680001, "end_s": 663.0136125680001, "duration_s": 600, "covered": true, "certified": true, "definition": "初代32个首调用全部成功finished_s最大值+60s开始，固定600s；绝不缩窗，不将900s当600s"}`
- pause_resume: 窗口 `{"ready_s": 3.1123259819869418, "start_s": 63.11232598198694, "end_s": 663.1123259819869, "duration_s": 600, "covered": true, "certified": true, "definition": "初代32个首调用全部成功finished_s最大值+60s开始，固定600s；绝不缩窗，不将900s当600s"}`

|指标|keep_running|pause_resume|正式配对差值|诊断差值|
|---|---:|---:|---:|---:|
|mean_rss_savings_mib|25507.287721036795|13084.642933821922|12422.644787214873|12422.644787214873|
|cpu_time_delta_s|5332.234903407162|6287.103886502511|954.868983095349|954.868983095349|
|throughput_delta_calls_per_s|3.82|3.6883333333333335|-0.13166666666666638|-0.13166666666666638|
|mean_latency_delta_ms|2066.9753950841605|2109.187736860118|42.21234177595761|42.21234177595761|

RSS savings=常驻−暂停恢复；其余差值=暂停恢复−常驻。任一业务、安全失败或对应指标窗口无效则其正式配对值为null；诊断值不删除。
RSS只连接相邻有效点，CPU以原始计数差按跨窗比例分配；IO未知不补零、整组完整量不确定为null。

## 清理、代表采样与认证证据

### keep_running

- 前清理/周期清理（成功、失败、取消与漏过独立披露）：`{"native_periodic": {"policy": {"host_periodic_enabled": true, "host_periodic_interval_s": 1.0, "host_pre_run_enabled": true}, "events": 874, "errors": 0, "host_executions": 874, "periodic_executions": 874, "pre_run_executions": 0, "periodic_started_s": 0.05321544798789546, "periodic_missed_intervals": 27}, "native_pre_run": {"phase": "before_run", "status": "completed", "policy": {"host_periodic_enabled": true, "host_periodic_interval_s": 1.0, "host_pre_run_enabled": true}, "events": 1, "errors": 0, "host_executions": 1, "periodic_executions": 0, "pre_run_executions": 1, "periodic_started_s": null, "periodic_missed_intervals": 0}, "before_run": {"events": 1, "success": 1, "failure": 0, "cancelled": 0, "actual_start_interval_s": {"n": 0, "mean": null, "min": null, "max": null, "p50": null, "p95": null}, "duration_s": {"n": 1, "mean": 0.4403893050039187, "min": 0.4403893050039187, "max": 0.4403893050039187, "p50": 0.4403893050039187, "p95": 0.4403893050039187}}, "periodic": {"events": 874, "success": 874, "failure": 0, "cancelled": 0, "actual_start_interval_s": {"n": 873, "mean": 1.030928641392905, "min": 0.9980798640171997, "max": 2.0009776699880604, "p50": 1.0000014940160327, "p95": 1.0012564101954922}, "duration_s": {"n": 874, "mean": 0.44768947789284214, "min": 0.05053718399722129, "max": 1.6829645080142654, "p50": 0.3969677284912905, "p95": 0.8941771322002744}, "missed": 27}}`
- 代表槽：`{"mode": "periodic+lifecycle", "periodic": true, "interval_s": 1.0, "frequency_hz": 1.0, "selection": "one_fixed_slot_per_task_and_mode", "seed": 0, "representative_slots": {"gaia-audio-analysis": 14, "intercode-sql-recovery": 22, "tbench-data-anonymization": 24, "tbench-ks-solver-cpp": 4}, "timestamps": "actual counter observation time", "rss_integral": "sparse trapezoidal estimate; unknown coverage remains unknown"}`
- 代表点/周期tick/漏tick/实际间隔见analysis.json representatives；仅四个选中槽，禁止扩成总体。
- 整组IO、cache/physical/宿主辅助指标及宿主其他用户干扰说明见analysis.json。
- 认证问题：
  - 无

### pause_resume

- 前清理/周期清理（成功、失败、取消与漏过独立披露）：`{"native_periodic": {"policy": {"host_periodic_enabled": true, "host_periodic_interval_s": 1.0, "host_pre_run_enabled": true}, "events": 63, "errors": 0, "host_executions": 63, "periodic_executions": 63, "pre_run_executions": 0, "periodic_started_s": 0.05273607900016941, "periodic_missed_intervals": 841}, "native_pre_run": {"phase": "before_run", "status": "completed", "policy": {"host_periodic_enabled": true, "host_periodic_interval_s": 1.0, "host_pre_run_enabled": true}, "events": 1, "errors": 0, "host_executions": 1, "periodic_executions": 0, "pre_run_executions": 1, "periodic_started_s": null, "periodic_missed_intervals": 0}, "before_run": {"events": 1, "success": 1, "failure": 0, "cancelled": 0, "actual_start_interval_s": {"n": 0, "mean": null, "min": null, "max": null, "p50": null, "p95": null}, "duration_s": {"n": 1, "mean": 0.09565355599625036, "min": 0.09565355599625036, "max": 0.09565355599625036, "p50": 0.09565355599625036, "p95": 0.09565355599625036}}, "periodic": {"events": 63, "success": 63, "failure": 0, "cancelled": 0, "actual_start_interval_s": {"n": 62, "mean": 14.564520640355054, "min": 0.9992935030022636, "max": 20.999319672991987, "p50": 15.001145920003182, "p95": 20.000023077194054}, "duration_s": {"n": 63, "mean": 13.840354206159688, "min": 0.039148921001469716, "max": 20.382896338007413, "p50": 14.446965943992836, "p95": 19.628181761989254}, "missed": 841}}`
- 代表槽：`{"mode": "periodic+lifecycle", "periodic": true, "interval_s": 1.0, "frequency_hz": 1.0, "selection": "one_fixed_slot_per_task_and_mode", "seed": 0, "representative_slots": {"gaia-audio-analysis": 14, "intercode-sql-recovery": 22, "tbench-data-anonymization": 24, "tbench-ks-solver-cpp": 4}, "timestamps": "actual counter observation time", "rss_integral": "sparse trapezoidal estimate; unknown coverage remains unknown"}`
- 代表点/周期tick/漏tick/实际间隔见analysis.json representatives；仅四个选中槽，禁止扩成总体。
- 整组IO、cache/physical/宿主辅助指标及宿主其他用户干扰说明见analysis.json。
- 认证问题：
  - 无

