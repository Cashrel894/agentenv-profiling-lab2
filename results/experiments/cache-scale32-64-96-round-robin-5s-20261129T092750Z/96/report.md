# 96槽常驻／暂停恢复：宿主定时清缓存5s

运行前宿主清缓存保持开启。每模式各一次，固定顺序先常驻后暂停恢复；只作描述性对比。
900s是实际运行时限；下列固定600s是另行定义的分析窗口，覆盖不足不缩短。

## 全场景（主比较）

|模式|运行状态|成功调用|失败调用|取消/未完成调用|完整代数|认证|
|---|---|---:|---:|---|---:|---|
|keep_running|time_limit_reached|9820|0|未知（原生无在途调用开始证据）|3006|True|
|pause_resume|failed|5404|45|未知（原生无在途调用开始证据）|1548|False|

取消生命周期事件和末代未完成数独立保留于analysis.json；不得当成取消调用精确数。

全场景吞吐分母为原生起止实测时间（含清理）；全场景资源缺少初末覆盖时完整值为null，原生观测诊断仍保留。

|全场景指标|keep_running|pause_resume|正式差值|诊断差值|
|---|---:|---:|---:|---:|
|successful_calls|9820|5404|None|None|
|failed_calls|0|45|None|None|
|complete_generations|3006|1548|None|None|
|mean_latency_delta_ms|1993.9990224270957|1818.9813419319116|None|-175.0176804951841|
|throughput_delta_calls_per_elapsed_s|10.875573651624117|5.993367795094643|None|-4.882205856529475|
|mean_rss_savings_mib|None|None|None|None|
|cpu_time_delta_s|None|None|None|None|

## 任务吞吐量（独立于工具调用吞吐）

每项任务的完整成功轮数除以本场景原生单调墙钟窗口（含启动和清理）。未认证场景仅供诊断。

|模式|任务|完整轮数|轮次/min|窗口 (s)|
|---|---|---:|---:|---:|
|keep_running|tbench-ks-solver-cpp|728|48.38|902.941|
|keep_running|gaia-audio-analysis|720|47.84|902.941|
|keep_running|intercode-sql-recovery|653|43.39|902.941|
|keep_running|tbench-data-anonymization|905|60.14|902.941|
|pause_resume|tbench-ks-solver-cpp|21|1.40|901.663|
|pause_resume|gaia-audio-analysis|91|6.06|901.663|
|pause_resume|intercode-sql-recovery|583|38.79|901.663|
|pause_resume|tbench-data-anonymization|853|56.76|901.663|

## 固定600s（96个初代首调用成功最大finished_s + 60s）

- keep_running: 窗口 `{"ready_s": 95.51953855901957, "start_s": 155.51953855901957, "end_s": 755.5195385590196, "duration_s": 600, "covered": true, "certified": true, "definition": "初代96个首调用全部成功finished_s最大值+60s开始，固定600s；绝不缩窗，不将900s当600s"}`
- pause_resume: 窗口 `{"ready_s": 94.60614404501393, "start_s": 154.60614404501393, "end_s": 754.6061440450139, "duration_s": 600, "covered": true, "certified": false, "definition": "初代96个首调用全部成功finished_s最大值+60s开始，固定600s；绝不缩窗，不将900s当600s"}`

|指标|keep_running|pause_resume|正式配对差值|诊断差值|
|---|---:|---:|---:|---:|
|mean_rss_savings_mib|76716.12921589418|12036.793981242387|None|64679.33523465179|
|cpu_time_delta_s|16269.428145840413|7620.590821400702|None|-8648.837324439712|
|throughput_delta_calls_per_s|11.505|6.375|None|-5.130000000000001|
|mean_latency_delta_ms|2016.6645517345573|1407.3197107040871|None|-609.3448410304702|

RSS savings=常驻−暂停恢复；其余差值=暂停恢复−常驻。任一业务、安全失败或对应指标窗口无效则其正式配对值为null；诊断值不删除。
RSS只连接相邻有效点，CPU以原始计数差按跨窗比例分配；IO未知不补零、整组完整量不确定为null。

## 清理、代表采样与认证证据

### keep_running

- 前清理/周期清理（成功、失败、取消与漏过独立披露）：`{"native_periodic": {"policy": {"host_periodic_enabled": true, "host_periodic_interval_s": 5.0, "host_pre_run_enabled": true}, "events": 180, "errors": 0, "host_executions": 180, "periodic_executions": 180, "pre_run_executions": 0, "periodic_started_s": 0.05525092198513448, "periodic_missed_intervals": 0}, "native_pre_run": {"phase": "before_run", "status": "completed", "policy": {"host_periodic_enabled": true, "host_periodic_interval_s": 5.0, "host_pre_run_enabled": true}, "events": 1, "errors": 0, "host_executions": 1, "periodic_executions": 0, "pre_run_executions": 1, "periodic_started_s": null, "periodic_missed_intervals": 0}, "before_run": {"events": 1, "success": 1, "failure": 0, "cancelled": 0, "actual_start_interval_s": {"n": 0, "mean": null, "min": null, "max": null, "p50": null, "p95": null}, "duration_s": {"n": 1, "mean": 0.3783991470118053, "min": 0.3783991470118053, "max": 0.3783991470118053, "p50": 0.3783991470118053, "p95": 0.3783991470118053}}, "periodic": {"events": 180, "success": 180, "failure": 0, "cancelled": 0, "actual_start_interval_s": {"n": 179, "mean": 4.999995193027959, "min": 4.991301251982804, "max": 5.008871283032931, "p50": 5.000030899012927, "p95": 5.000929351692321}, "duration_s": {"n": 180, "mean": 2.3621844870077138, "min": 0.22216833202401176, "max": 4.489355425990652, "p50": 2.3424990289786365, "p95": 3.64876514506177}, "missed": 0}}`
- 代表槽：`{"mode": "periodic+lifecycle", "periodic": true, "interval_s": 0.1, "frequency_hz": 10.0, "selection": "one_fixed_slot_per_task_and_mode", "seed": 0, "representative_slots": {"gaia-audio-analysis": 36, "intercode-sql-recovery": 61, "tbench-data-anonymization": 73, "tbench-ks-solver-cpp": 8}, "timestamps": "actual counter observation time", "rss_integral": "sparse trapezoidal estimate; unknown coverage remains unknown"}`
- 代表点/周期tick/漏tick/实际间隔见analysis.json representatives；仅四个选中槽，禁止扩成总体。
- 整组IO、cache/physical/宿主辅助指标及宿主其他用户干扰说明见analysis.json。
- 认证问题：
  - 无

### pause_resume

- 前清理/周期清理（成功、失败、取消与漏过独立披露）：`{"native_periodic": {"policy": {"host_periodic_enabled": true, "host_periodic_interval_s": 5.0, "host_pre_run_enabled": true}, "events": 49, "errors": 0, "host_executions": 49, "periodic_executions": 49, "pre_run_executions": 0, "periodic_started_s": 0.05507506901631132, "periodic_missed_intervals": 129}, "native_pre_run": {"phase": "before_run", "status": "completed", "policy": {"host_periodic_enabled": true, "host_periodic_interval_s": 5.0, "host_pre_run_enabled": true}, "events": 1, "errors": 0, "host_executions": 1, "periodic_executions": 0, "pre_run_executions": 1, "periodic_started_s": null, "periodic_missed_intervals": 0}, "before_run": {"events": 1, "success": 1, "failure": 0, "cancelled": 0, "actual_start_interval_s": {"n": 0, "mean": null, "min": null, "max": null, "p50": null, "p95": null}, "duration_s": {"n": 1, "mean": 0.15893794497242197, "min": 0.15893794497242197, "max": 0.15893794497242197, "p50": 0.15893794497242197, "p95": 0.15893794497242197}}, "periodic": {"events": 49, "success": 48, "failure": 0, "cancelled": 1, "actual_start_interval_s": {"n": 48, "mean": 18.43750267366583, "min": 4.999896898982115, "max": 39.99998649902409, "p50": 19.999211191490758, "p95": 25.0006483011879}, "duration_s": {"n": 49, "mean": 16.05007892766877, "min": 0.6528454129584134, "max": 35.7439249039744, "p50": 16.961082118970808, "p95": 22.80582353199132}, "missed": 129}}`
- 代表槽：`{"mode": "periodic+lifecycle", "periodic": true, "interval_s": 0.1, "frequency_hz": 10.0, "selection": "one_fixed_slot_per_task_and_mode", "seed": 0, "representative_slots": {"gaia-audio-analysis": 36, "intercode-sql-recovery": 61, "tbench-data-anonymization": 73, "tbench-ks-solver-cpp": 8}, "timestamps": "actual counter observation time", "rss_integral": "sparse trapezoidal estimate; unknown coverage remains unknown"}`
- 代表点/周期tick/漏tick/实际间隔见analysis.json representatives；仅四个选中槽，禁止扩成总体。
- 整组IO、cache/physical/宿主辅助指标及宿主其他用户干扰说明见analysis.json。
- 认证问题：
  - execution.cleanup_verified缺失或未通过
  - execution.lifecycle_complete缺失或未通过
  - 执行返回码非0或缺失
  - worker未完整成功
  - 01a226d0-7deb-74b0-b1c3-00a24f7e9888: 业务调用失败或结果未知
  - 01a226d0-7fc1-71d2-8721-6826e4500127: 业务调用失败或结果未知
  - 01a226d0-8b61-7fe1-923d-924c26cbdfdd: 业务调用失败或结果未知
  - 01a226d0-8fbe-7013-b65a-b5c070dec055: 业务调用失败或结果未知
  - 01a226d0-9712-7ef3-a7a9-3e98777d294d: 业务调用失败或结果未知
  - 01a226d0-9906-7192-89e3-3f7084c3e4a8: 业务调用失败或结果未知
  - 01a226d0-9dbf-7a10-9b1d-c581f88845ea: 业务调用失败或结果未知
  - 01a226d0-a029-7370-a3f2-ac59763810b9: 业务调用失败或结果未知
  - 01a226d0-a14a-7c22-bf23-ea92ffe21f5c: 业务调用失败或结果未知
  - 01a226d0-a275-7bd3-a403-bc6227d4c479: 业务调用失败或结果未知
  - 01a226d0-a2ab-7d20-928b-e9ece6c43d89: 业务调用失败或结果未知
  - 01a226d0-a59e-7ea2-b0b4-9c89470ab0c4: 业务调用失败或结果未知
  - 01a226d0-a589-7761-8317-fa13a9bb22d1: 业务调用失败或结果未知
  - 01a226d0-a589-7761-8317-fa336ff4276e: 业务调用失败或结果未知
  - 01a226d0-a8e8-7e72-a07a-1ae0a49572ad: 业务调用失败或结果未知
  - 01a226d0-a92f-7842-953d-d58577b428a6: 业务调用失败或结果未知
  - 01a226d0-ac3b-7511-ad65-09d7fba10fe7: 业务调用失败或结果未知
  - 01a226d0-ae1e-7f93-b953-a1046d0b2313: 业务调用失败或结果未知
  - 01a226d0-b782-78f2-a442-b060641f9d03: 业务调用失败或结果未知
  - 01a226d0-b834-7350-812d-7aca8d64e979: 业务调用失败或结果未知
  - 01a226d0-bd23-7ff3-88f8-e261bb94dd6f: 业务调用失败或结果未知
  - 01a226d0-bd9c-7790-9274-2bb4870a357c: 业务调用失败或结果未知
  - 01a226d0-c835-7502-b55b-15c6143e4665: 业务调用失败或结果未知
  - 01a226d0-c86a-70a3-bd56-125a76a4b80b: 业务调用失败或结果未知
  - 01a226d0-c869-7480-8bae-d96c51824e01: 业务调用失败或结果未知
  - 01a226d0-c9ef-75a3-829a-2fd9d4b7fce3: 业务调用失败或结果未知
  - 01a226d0-cb0a-76b0-a43d-83d09a7fccc3: 业务调用失败或结果未知
  - 01a226d0-cba0-7273-8749-a82e0a818d7b: 业务调用失败或结果未知
  - 01a226d0-cdbc-7812-8183-fd71b775b4f8: 业务调用失败或结果未知
  - 01a226d0-d63e-79e3-bfbc-f7ab27a85e7b: 业务调用失败或结果未知
  - 01a226d0-d69e-7ae1-ba43-fdbf4e0d4ae1: 业务调用失败或结果未知
  - 01a226d0-d9ab-7b42-9d16-36cc0f5f8faf: 业务调用失败或结果未知
  - 01a226d0-dd1c-74d1-8d5f-5748104416fc: 业务调用失败或结果未知
  - 01a226d0-e909-7bb2-bdc0-69548631ec83: 业务调用失败或结果未知
  - 01a226d0-ea76-7ef2-bb08-c96b75149aa7: 业务调用失败或结果未知
  - 01a226d0-ed16-7aa0-9759-a821f390bb57: 业务调用失败或结果未知
  - 01a226d0-f057-79e0-87ca-62bc0392d33f: 业务调用失败或结果未知
  - 01a226d0-f95a-7893-baf3-15d749e0cadc: 业务调用失败或结果未知
  - 01a226d0-fafa-7cb1-9b93-1057505387c7: 业务调用失败或结果未知
  - 01a226d0-ff9b-7e81-8c8e-2b227d16567f: 业务调用失败或结果未知
  - 01a226d0-ffad-75f3-a918-058233d7ebcc: 业务调用失败或结果未知
  - 01a226d1-01ee-7430-b057-62f0dcd9b845: 业务调用失败或结果未知
  - 01a226d1-04f1-7661-98fc-1a6ec9c5d998: 业务调用失败或结果未知
  - 01a226d1-070b-7b80-9e6e-dd3f887b847a: 业务调用失败或结果未知
  - 01a226d1-1417-7b43-baa2-39f1f87af1c2: 业务调用失败或结果未知
  - 全场景非正常900s时限结束或有原生错误
  - 槽0: 缺少窗后成功后继调用
  - 槽1: 缺少窗后成功后继调用
  - 槽2: 缺少窗后成功后继调用
  - 槽3: 缺少窗后成功后继调用
  - 槽4: 缺少窗后成功后继调用
  - 槽5: 缺少窗后成功后继调用
  - 槽6: 缺少窗后成功后继调用
  - 槽7: 缺少窗后成功后继调用
  - 槽8: 缺少窗后成功后继调用
  - 槽9: 缺少窗后成功后继调用
  - 槽10: 缺少窗后成功后继调用
  - 槽11: 缺少窗后成功后继调用
  - 槽12: 缺少窗后成功后继调用
  - 槽13: 缺少窗后成功后继调用
  - 槽14: 缺少窗后成功后继调用
  - 槽15: 缺少窗后成功后继调用
  - 槽16: 缺少窗后成功后继调用
  - 槽17: 缺少窗后成功后继调用
  - 槽18: 缺少窗后成功后继调用
  - 槽19: 缺少窗后成功后继调用
  - 槽20: 缺少窗后成功后继调用
  - 槽21: 缺少窗后成功后继调用
  - 槽22: 缺少窗后成功后继调用
  - 槽23: 缺少窗后成功后继调用
  - 槽24: 缺少窗后成功后继调用
  - 槽25: 缺少窗后成功后继调用
  - 槽26: 缺少窗后成功后继调用
  - 槽27: 缺少窗后成功后继调用
  - 槽29: 缺少窗后成功后继调用
  - 槽30: 缺少窗后成功后继调用
  - 槽31: 缺少窗后成功后继调用
  - 槽32: 缺少窗后成功后继调用
  - 槽33: 缺少窗后成功后继调用
  - 槽34: 缺少窗后成功后继调用
  - 槽35: 缺少窗后成功后继调用
  - 槽36: 缺少窗后成功后继调用
  - 槽37: 缺少窗后成功后继调用
  - 槽38: 缺少窗后成功后继调用
  - 槽39: 缺少窗后成功后继调用
  - 槽40: 缺少窗后成功后继调用
  - 槽41: 缺少窗后成功后继调用
  - 槽42: 缺少窗后成功后继调用
  - 槽43: 缺少窗后成功后继调用
  - 槽44: 缺少窗后成功后继调用
  - 槽45: 缺少窗后成功后继调用

