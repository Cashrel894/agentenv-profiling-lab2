# 32槽常驻／暂停恢复：宿主定时清缓存5s

运行前宿主清缓存保持开启。每模式各一次，固定顺序先常驻后暂停恢复；只作描述性对比。
900s是实际运行时限；下列固定600s是另行定义的分析窗口，覆盖不足不缩短。

## 全场景（主比较）

|模式|运行状态|成功调用|失败调用|取消/未完成调用|完整代数|认证|
|---|---|---:|---:|---|---:|---|
|keep_running|time_limit_reached|3507|0|未知（原生无在途调用开始证据）|1075|True|
|pause_resume|time_limit_reached|3313|0|未知（原生无在途调用开始证据）|1014|True|

取消生命周期事件和末代未完成数独立保留于analysis.json；不得当成取消调用精确数。

全场景吞吐分母为原生起止实测时间（含清理）；全场景资源缺少初末覆盖时完整值为null，原生观测诊断仍保留。

|全场景指标|keep_running|pause_resume|正式差值|诊断差值|
|---|---:|---:|---:|---:|
|successful_calls|3507|3313|-194|None|
|failed_calls|0|0|0|None|
|complete_generations|1075|1014|-61|None|
|mean_latency_delta_ms|1838.9629088994059|2163.6536329607766|324.6907240613707|324.6907240613707|
|throughput_delta_calls_per_elapsed_s|3.891039013707375|3.673768908423113|-0.21727010528426183|-0.21727010528426183|
|mean_rss_savings_mib|None|None|None|None|
|cpu_time_delta_s|None|None|None|None|

## 固定600s（32个初代首调用成功最大finished_s + 60s）

- keep_running: 窗口 `{"ready_s": 3.0521591150027234, "start_s": 63.05215911500272, "end_s": 663.0521591150027, "duration_s": 600, "covered": true, "certified": true, "definition": "初代32个首调用全部成功finished_s最大值+60s开始，固定600s；绝不缩窗，不将900s当600s"}`
- pause_resume: 窗口 `{"ready_s": 3.19755474399426, "start_s": 63.19755474399426, "end_s": 663.1975547439943, "duration_s": 600, "covered": true, "certified": true, "definition": "初代32个首调用全部成功finished_s最大值+60s开始，固定600s；绝不缩窗，不将900s当600s"}`

|指标|keep_running|pause_resume|正式配对差值|诊断差值|
|---|---:|---:|---:|---:|
|mean_rss_savings_mib|25227.655915943684|13401.43065579154|11826.225260152143|11826.225260152143|
|cpu_time_delta_s|4915.226196406449|6347.447679599439|1432.2214831929896|1432.2214831929896|
|throughput_delta_calls_per_s|3.915|3.65|-0.2650000000000001|-0.2650000000000001|
|mean_latency_delta_ms|1832.7396951999222|2186.0920065922196|353.35231139229745|353.35231139229745|

RSS savings=常驻−暂停恢复；其余差值=暂停恢复−常驻。任一业务、安全失败或对应指标窗口无效则其正式配对值为null；诊断值不删除。
RSS只连接相邻有效点，CPU以原始计数差按跨窗比例分配；IO未知不补零、整组完整量不确定为null。

## 清理、代表采样与认证证据

### keep_running

- 前清理/周期清理（成功、失败、取消与漏过独立披露）：`{"native_periodic": {"policy": {"host_periodic_enabled": true, "host_periodic_interval_s": 5.0, "host_pre_run_enabled": true}, "events": 180, "errors": 0, "host_executions": 180, "periodic_executions": 180, "pre_run_executions": 0, "periodic_started_s": 0.05685124400770292, "periodic_missed_intervals": 0}, "native_pre_run": {"phase": "before_run", "status": "completed", "policy": {"host_periodic_enabled": true, "host_periodic_interval_s": 5.0, "host_pre_run_enabled": true}, "events": 1, "errors": 0, "host_executions": 1, "periodic_executions": 0, "pre_run_executions": 1, "periodic_started_s": null, "periodic_missed_intervals": 0}, "before_run": {"events": 1, "success": 1, "failure": 0, "cancelled": 0, "actual_start_interval_s": {"n": 0, "mean": null, "min": null, "max": null, "p50": null, "p95": null}, "duration_s": {"n": 1, "mean": 0.1508936239988543, "min": 0.1508936239988543, "max": 0.1508936239988543, "p50": 0.1508936239988543, "p95": 0.1508936239988543}}, "periodic": {"events": 180, "success": 180, "failure": 0, "cancelled": 0, "actual_start_interval_s": {"n": 179, "mean": 4.999997359379871, "min": 4.998115844995482, "max": 5.0020098719978705, "p50": 5.000002358981874, "p95": 5.001468752199434}, "duration_s": {"n": 180, "mean": 1.0359703639103424, "min": 0.23093088599853218, "max": 2.2129915920086205, "p50": 0.9615212005010108, "p95": 1.7683020817436028}, "missed": 0}}`
- 代表槽：`{"mode": "periodic+lifecycle", "periodic": true, "interval_s": 1.0, "frequency_hz": 1.0, "selection": "one_fixed_slot_per_task_and_mode", "seed": 0, "representative_slots": {"gaia-audio-analysis": 14, "intercode-sql-recovery": 22, "tbench-data-anonymization": 24, "tbench-ks-solver-cpp": 4}, "timestamps": "actual counter observation time", "rss_integral": "sparse trapezoidal estimate; unknown coverage remains unknown"}`
- 代表点/周期tick/漏tick/实际间隔见analysis.json representatives；仅四个选中槽，禁止扩成总体。
- 整组IO、cache/physical/宿主辅助指标及宿主其他用户干扰说明见analysis.json。
- 认证问题：
  - 无

### pause_resume

- 前清理/周期清理（成功、失败、取消与漏过独立披露）：`{"native_periodic": {"policy": {"host_periodic_enabled": true, "host_periodic_interval_s": 5.0, "host_pre_run_enabled": true}, "events": 53, "errors": 0, "host_executions": 53, "periodic_executions": 53, "pre_run_executions": 0, "periodic_started_s": 0.057930404000217095, "periodic_missed_intervals": 125}, "native_pre_run": {"phase": "before_run", "status": "completed", "policy": {"host_periodic_enabled": true, "host_periodic_interval_s": 5.0, "host_pre_run_enabled": true}, "events": 1, "errors": 0, "host_executions": 1, "periodic_executions": 0, "pre_run_executions": 1, "periodic_started_s": null, "periodic_missed_intervals": 0}, "before_run": {"events": 1, "success": 1, "failure": 0, "cancelled": 0, "actual_start_interval_s": {"n": 0, "mean": null, "min": null, "max": null, "p50": null, "p95": null}, "duration_s": {"n": 1, "mean": 0.09964655601652339, "min": 0.09964655601652339, "max": 0.09964655601652339, "p50": 0.09964655601652339, "p95": 0.09964655601652339}}, "periodic": {"events": 53, "success": 52, "failure": 0, "cancelled": 1, "actual_start_interval_s": {"n": 52, "mean": 17.019209888942267, "min": 9.99918944798992, "max": 25.000606810004683, "p50": 15.000419907504693, "p95": 24.99974982329004}, "duration_s": {"n": 53, "mean": 14.43362107766432, "min": 6.935368823003955, "max": 22.09780913501163, "p50": 13.991509879007936, "p95": 20.433208336192184}, "missed": 125}}`
- 代表槽：`{"mode": "periodic+lifecycle", "periodic": true, "interval_s": 1.0, "frequency_hz": 1.0, "selection": "one_fixed_slot_per_task_and_mode", "seed": 0, "representative_slots": {"gaia-audio-analysis": 14, "intercode-sql-recovery": 22, "tbench-data-anonymization": 24, "tbench-ks-solver-cpp": 4}, "timestamps": "actual counter observation time", "rss_integral": "sparse trapezoidal estimate; unknown coverage remains unknown"}`
- 代表点/周期tick/漏tick/实际间隔见analysis.json representatives；仅四个选中槽，禁止扩成总体。
- 整组IO、cache/physical/宿主辅助指标及宿主其他用户干扰说明见analysis.json。
- 认证问题：
  - 无

