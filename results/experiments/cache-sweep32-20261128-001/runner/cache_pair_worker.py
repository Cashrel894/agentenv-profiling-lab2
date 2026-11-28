"""本轮缓存对比的唯一提权入口；不安装、不修复、不重试。

control.json 记录 identity/provenance、preflight、before/after、cli、created_ids、
storage_verified、controls_restored/oom_deltas；not_started 与原生负载失败分开。
凭据只走 stdin 第一行；执行期间第二行 CANCEL 或 EOF 仅转发一次 SIGINT，
由原生 CLI 完成沙箱清理和资源恢复。所有异常只记录类型。
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import select
import signal
import stat
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone


LAB = Path(__file__).absolute().parent.parent
SOURCE = LAB.parent / 'agentenv-profiler' / 'src'
GROUP = Path('/sys/fs/cgroup/system.slice/aenv.service')
MODES = ('keep_running', 'pause_resume')
ENVIRONMENT_NAMES = frozenset(('E2B_API_KEY', 'E2B_API_URL', 'E2B_SANDBOX_URL'))
CONTROL_NAMES = ('memory.max', 'memory.high', 'cpu.max', 'memory.swap.max', 'io.max')
SERVICE_COMMAND = ['/usr/bin/systemctl', 'show', 'aenv.service', '-p', 'ActiveState', '-p', 'MainPID']


def checked_path(path, *, directory=False):
    """拒绝路径别名及每一级符号链接，包括断链。"""
    path = Path(path)
    if not path.is_absolute() or '..' in path.parts or str(path) != os.path.abspath(path):
        raise ValueError('path')
    for item in (*reversed(path.parents), path):
        info = item.lstat()
        if stat.S_ISLNK(info.st_mode):
            raise ValueError('symlink')
    info = path.stat()
    if not (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)):
        raise ValueError('file_type')
    return path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require_digest(value):
    if not isinstance(value, str) or not re.fullmatch('[0-9a-f]{64}', value):
        raise ValueError('sha256')
    return value


def source_hashes(root):
    """src 中全部源码/资源，不把运行时字节码当源码，也不跟随符号链接。"""
    checked_path(root, directory=True)
    result = {}
    for directory, folders, filenames in os.walk(root, followlinks=False):
        for name in folders:
            if (Path(directory) / name).is_symlink():
                raise ValueError('source_symlink')
        folders[:] = [name for name in folders if name != '__pycache__']
        for name in filenames:
            path = Path(directory) / name
            checked_path(path)
            if path.suffix not in ('.pyc', '.pyo'):
                result[path.relative_to(root).as_posix()] = digest(path)
    return result


def validate_manifest(manifest, manifest_path, mode):
    campaign = manifest_path.parent.name
    if (not isinstance(manifest, dict) or manifest.get('schema_version') != 1
            or manifest.get('campaign') != campaign
            or manifest.get('order') != list(MODES)
            or manifest.get('memory_mib') != 200704
            or manifest.get('sample_intervals_s') != {'group': 0.1, 'sandbox': 1}
            or manifest.get('authorization', {}).get('scoped_root') is not True
            or not isinstance(manifest['authorization'].get('scope'), str)
            or not manifest['authorization']['scope'].strip()):
        raise ValueError('manifest_contract')
    if digest(checked_path(Path(__file__).absolute())) != require_digest(manifest.get('worker_sha256')):
        raise ValueError('worker_sha256')
    lab_files = manifest.get('lab_files')
    required_helpers = {'scripts/cache_pair_worker.py', 'scripts/preformal_storage.py',
                        'scripts/formal_runtime.py', 'scripts/profiler_patch.py'}
    if not isinstance(lab_files, dict) or not required_helpers.issubset(lab_files):
        raise ValueError('lab_inventory')
    for name, value in lab_files.items():
        if (not isinstance(name, str) or Path(name).is_absolute() or '..' in Path(name).parts
                or Path(name).as_posix() != name):
            raise ValueError('lab_name')
        if digest(checked_path(LAB / name)) != require_digest(value):
            raise ValueError('lab_sha256')
    profiler = manifest['profiler']
    if (not isinstance(profiler.get('head'), str)
            or not re.fullmatch('[0-9a-f]{40}', profiler['head'])
            or profiler.get('source_root') != str(SOURCE)):
        raise ValueError('source_identity')
    expected = profiler.get('files')
    if not isinstance(expected, dict) or not expected:
        raise ValueError('source_inventory')
    for name, value in expected.items():
        if (not isinstance(name, str) or Path(name).is_absolute() or '..' in Path(name).parts
                or Path(name).as_posix() != name):
            raise ValueError('source_name')
        require_digest(value)
    actual = source_hashes(SOURCE)
    if actual != expected:
        raise ValueError('source_sha256')
    config = LAB / 'configs' / 'experiments' / campaign / (mode + '.toml')
    spec = manifest['configs'][mode]
    if spec.get('path') != config.relative_to(LAB).as_posix():
        raise ValueError('config_path')
    checked_path(config)
    if digest(config) != require_digest(spec.get('sha256')):
        raise ValueError('config_sha256')
    return config, actual


def read_credentials(descriptor):
    data = bytearray()
    while len(data) < 65536:
        item = os.read(descriptor, 1)
        if item == b'\n':
            break
        if not item:
            raise ValueError('credential_eof')
        data.extend(item)
    else:
        raise ValueError('credential_size')
    value = json.loads(data)
    if not isinstance(value, dict) or set(value) != ENVIRONMENT_NAMES:
        raise ValueError('credential_names')
    if any(not isinstance(item, str) or not item or '\x00' in item or '\n' in item or '\r' in item
           for item in value.values()):
        raise ValueError('credential_value')
    if any(secret in argument for secret in value.values() for argument in sys.argv):
        raise ValueError('credential_argument')
    return value


class RedactedStream:
    """保留原生逐行日志；跨 write 分片的凭据也不得流入 controller 日志。"""
    def __init__(self, stream, values):
        self.stream = stream
        self.values = sorted(values, key=len, reverse=True)
        self.pending = ''
        self.lock = threading.Lock()

    def write(self, value):
        with self.lock:
            self.pending += value
            while '\n' in self.pending:
                line, self.pending = self.pending.split('\n', 1)
                self.stream.write(self.redact(line) + '\n')
        return len(value)

    def redact(self, text):
        for value in self.values:
            text = text.replace(value, '[REDACTED]')
        return text

    def flush(self):
        self.stream.flush()

    def finish(self):
        with self.lock:
            if self.pending:
                self.stream.write(self.redact(self.pending))
                self.pending = ''
            self.stream.flush()

    def isatty(self):
        return False

    @property
    def encoding(self):
        return self.stream.encoding


def snapshot(case):
    result = {'controls': {}, 'missing': [], 'errors': []}
    for name in (*CONTROL_NAMES, 'memory.events'):
        try:
            result['controls'][name] = (GROUP / name).read_text().strip()
        except FileNotFoundError:
            result['controls'][name] = None
            result['missing'].append(name)
        except OSError as error:
            result['errors'].append({'operation': name, 'type': type(error).__name__})
    try:
        info = GROUP.stat()
        result['group_root'] = {'path': str(GROUP), 'device': info.st_dev, 'inode': info.st_ino}
        properties = subprocess.run(SERVICE_COMMAND, check=True, capture_output=True, text=True, timeout=10)
        result['service'] = dict(line.split('=', 1) for line in properties.stdout.splitlines())
        result['service']['MainPID'] = int(result['service']['MainPID'])
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        result['errors'].append({'operation': 'service', 'type': type(error).__name__})
    try:
        disk = os.statvfs(case)
        result['disk'] = {'free_bytes': disk.f_bavail * disk.f_frsize, 'total_bytes': disk.f_blocks * disk.f_frsize}
        result['memory_kib'] = {line.split(':', 1)[0]: int(line.split()[1])
                                for line in Path('/proc/meminfo').read_text().splitlines()
                                if line.startswith(('MemTotal:', 'MemAvailable:', 'SwapTotal:'))}
        cpu = Path('/proc/cpuinfo').read_text().splitlines()
        result['cpu'] = {'logical_count': os.cpu_count(), 'affinity': sorted(os.sched_getaffinity(0)),
                         'models': sorted({line.split(':', 1)[1].strip() for line in cpu
                                           if line.startswith('model name')})}
    except (OSError, ValueError) as error:
        result['errors'].append({'operation': 'host', 'type': type(error).__name__})
    return result


def compare_snapshots(record):
    before, after = record['before'], record['after']
    old, new = before['controls'], after['controls']
    record['controls_restored'] = (not before['errors'] and not after['errors']
                                   and all(name in old and old.get(name) == new.get(name) for name in CONTROL_NAMES)
                                   and before.get('group_root') == after.get('group_root'))
    record['unchanged_unconfigured_dimensions'] = {
        name: name in old and old.get(name) == new.get(name) for name in CONTROL_NAMES if name != 'memory.max'}
    record['service_unchanged'] = before.get('service') == after.get('service')
    record['oom_check_complete'] = False
    record['oom_deltas'] = {}
    try:
        first = dict((key, int(value)) for key, value in (line.split() for line in old['memory.events'].splitlines()))
        last = dict((key, int(value)) for key, value in (line.split() for line in new['memory.events'].splitlines()))
        for name in ('oom', 'oom_kill', 'oom_group_kill'):
            if name in first or name in last:
                record['oom_deltas'][name] = last[name] - first[name]
        record['oom_check_complete'] = all(name in record['oom_deltas'] for name in ('oom', 'oom_kill'))
    except (KeyError, ValueError):
        record['errors'].append({'phase': 'controls', 'type': 'InvalidMemoryEvents'})


def validate_config(config, mode, policy):
    resources = config.resources
    if (resources is None or resources.cgroup_root != GROUP or resources.memory_mib != 200704
            or resources.cpu_cores is not None):
        raise ValueError('resource_scope')
    expected_counts = dict.fromkeys(('tbench-ks-solver-cpp', 'gaia-audio-analysis',
                                    'intercode-sql-recovery', 'tbench-data-anonymization'), 8)
    thinking = config.execution.thinking_time
    if (config.execution.modes != (mode,) or config.execution.concurrency
            or dict(config.execution.task_counts) != expected_counts
            or {task.id for task in config.tasks} != set(expected_counts)
            or config.execution.max_duration_s != 900 or not config.execution.repeat
            or config.execution.sandbox_timeout_s != 3600
            or thinking.mode != 'uniform' or thinking.min_s != 3 or thinking.max_s != 15):
        raise ValueError('execution_scope')
    if set(config.metrics.enabled) != {'rss', 'io', 'cpu', 'tool_call_latency'}:
        raise ValueError('metrics_scope')
    for name in ('rss', 'io', 'cpu'):
        options = getattr(config.metrics, name)
        if (options is None or options.identity_command_prefix or options.cgroup_roots != (GROUP,)
                or options.interval_s != 0.1):
            raise ValueError('monitor_scope')
    if config.metrics.cpu.per_sandbox is not True:
        raise ValueError('cpu_sampling_scope')
    if not config.metrics.sandbox.enabled or config.metrics.sandbox.interval_s != 1:
        raise ValueError('sandbox_sampling_scope')
    cache = config.cache_control
    enabled = policy.get('host_periodic_enabled')
    interval = policy.get('host_periodic_interval_s')
    if (policy.get('host_pre_run_enabled') is not True or not cache.host_pre_run_enabled
            or type(enabled) is not bool or cache.host_periodic_enabled is not enabled
            or type(interval) not in (int, float) or interval not in ((1, 5, 10, 30) if enabled else (30,))
            or cache.host_periodic_interval_s != interval):
        raise ValueError('cache_scope')


def collect_ids(raw):
    """原生顶层 summary 的所有场景、所有 task_results，不限代表沙箱。"""
    summary = json.loads(checked_path(raw / 'summary.json').read_text())
    scenarios = summary.get('scenarios')
    if not isinstance(scenarios, list):
        raise ValueError('summary_scenarios')
    ids = set()
    for scene in scenarios:
        results = scene.get('task_results')
        if not isinstance(results, dict):
            raise ValueError('summary_task_results')
        for result in results.values():
            values = result.get('sandbox_ids')
            if not isinstance(values, list) or any(not isinstance(value, str) or not value for value in values):
                raise ValueError('summary_sandbox_ids')
            ids.update(values)
    return sorted(ids)


def run_cli(cli_main, config, raw, record, descriptor):
    finished = threading.Event()
    lock = threading.Lock()

    # asyncio.Runner 将默认 SIGINT 转为取消并等待 finally。返回后的竞态也只会
    # 触发可捕获的 KeyboardInterrupt，不会被原生已移除的 SIGTERM handler 终止。

    def monitor():
        line = bytearray()
        while not finished.is_set():
            try:
                ready, _, _ = select.select([descriptor], [], [], 0.1)
                if not ready:
                    continue
                item = os.read(descriptor, 1)
            except (OSError, ValueError):
                item = b''
            if item and item != b'\n' and len(line) < 1024:
                line.extend(item)
                continue
            with lock:
                if finished.is_set():
                    return
                record['cancellation'] = {'source': 'controller_pipe' if item else 'controller_eof',
                                          'valid_protocol': bytes(line) == b'CANCEL' if item else True,
                                          'signal': signal.SIGINT}
                os.kill(os.getpid(), signal.SIGINT)
            return

    old_handler = signal.signal(signal.SIGINT, signal.default_int_handler)
    listener = threading.Thread(target=monitor, name='cache-pair-cancel', daemon=True)
    record['cli'] = {'started': True, 'start': clock(), 'returncode': None}
    record['status'] = 'running'
    try:
        listener.start()
        result = cli_main(['run', '--config', str(config), '--output', str(raw)])
        record['cli']['returncode'] = result if type(result) is int else 1
    except SystemExit as error:
        record['cli']['returncode'] = error.code if type(error.code) is int else (0 if error.code is None else 1)
    except BaseException as error:
        record['errors'].append({'phase': 'cli', 'type': type(error).__name__})
        record['cli']['returncode'] = 130 if isinstance(error, KeyboardInterrupt) else 1
    finally:
        with lock:
            finished.set()
        listener.join()
        signal.signal(signal.SIGINT, old_handler)
        record['cli']['end'] = clock()
    return record['cli']['returncode']


def clock():
    return {'wall': datetime.now(timezone.utc).isoformat(), 'wall_ns': time.time_ns(),
            'monotonic_ns': time.monotonic_ns()}


def readable_raw(raw):
    """仅开放本次新建原生结果，不触碰存储 secondary 状态目录。"""
    if not raw.exists():
        return
    for directory, folders, files in os.walk(raw, followlinks=False):
        for path in (Path(directory), *(Path(directory) / name for name in folders + files)):
            info = path.lstat()
            if not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)):
                raise ValueError('output_type')
            path.chmod(0o755 if stat.S_ISDIR(info.st_mode) else 0o644, follow_symlinks=False)


def main():
    sudo_uid = os.environ.get('SUDO_UID', '')
    if os.getuid() != 0 or os.geteuid() != 0 or not sudo_uid.isdecimal() or int(sudo_uid) <= 0:
        return 2
    invoking_user = pwd.getpwuid(int(sudo_uid))
    if invoking_user.pw_uid == 0:
        return 2
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True, type=Path)
    parser.add_argument('--mode', required=True, choices=MODES)
    args = parser.parse_args()
    os.environ.clear()
    os.environ.update(PATH='/usr/sbin:/usr/bin:/sbin:/bin', HOME='/root', LANG='C.UTF-8', PYTHONDONTWRITEBYTECODE='1')
    sys.dont_write_bytecode = True
    os.umask(0o022)
    storage_command = ['sudo', '-n', '/usr/bin/env',
                       'LD_LIBRARY_PATH=' + str(LAB / '.venv/lib/rocksdb-observer/usr/lib/x86_64-linux-gnu'),
                       sys.executable, '-B', str(LAB / 'scripts/preformal_storage.py'), '--storage-read']

    def scoped_processes(event, arguments):
        if event == 'subprocess.Popen':
            if arguments[1] == SERVICE_COMMAND or arguments[1] == storage_command:
                return
            raise PermissionError('unscoped_subprocess')
        if event in ('os.system', 'os.fork', 'os.forkpty', 'os.posix_spawn', 'os.exec'):
            raise PermissionError('unscoped_process')

    sys.addaudithook(scoped_processes)
    manifest_path = checked_path(args.manifest)
    campaign = manifest_path.parent.name
    if (not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]*', campaign)
            or manifest_path != LAB / 'results' / 'experiments' / campaign / 'manifest.json'):
        return 2
    case = checked_path(manifest_path.parent / args.mode, directory=True)
    case_fd = os.open(case, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    control_fd = None
    record = {'schema_version': 1, 'campaign': campaign, 'mode': args.mode, 'status': 'not_started',
              'identity': {'pid': os.getpid(), 'ppid': os.getppid(), 'uid': os.getuid(), 'euid': os.geteuid(),
                           'sudo_invoking_uid': invoking_user.pw_uid, 'python': sys.executable,
                           'isolated': sys.flags.isolated, 'dont_write_bytecode': sys.dont_write_bytecode},
              'start': clock(), 'cli': {'started': False, 'returncode': None},
              'preflight': {'passed': False, 'stage': 'manifest'}, 'errors': [], 'created_ids': [],
              'before': {}, 'after': {}, 'returncode': None, 'controls_restored': False,
              'oom_check_complete': False, 'oom_deltas': {}, 'storage_verified': False,
              'storage_checks': {'before': False, 'after': False}}
    exit_code = 1
    old_streams = None
    try:
        control_fd = os.open('control.json', os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                             0o644, dir_fd=case_fd)
        if not sys.flags.isolated:
            raise ValueError('isolated_interpreter_required')
        for name in ('raw', 'storage-before.json', 'storage-after.json', 'cache_control.jsonl'):
            if os.path.lexists(case / name):
                raise FileExistsError('reserved_output')
        manifest = json.loads(manifest_path.read_text())
        record['manifest_sha256'] = digest(manifest_path)
        config_path, hashes = validate_manifest(manifest, manifest_path, args.mode)
        record['provenance'] = {'profiler_head': manifest['profiler']['head'], 'source_root': str(SOURCE),
                                'source_sha256_before': hashes, 'config_path': str(config_path),
                                'config_sha256_before': digest(config_path), 'worker_sha256': digest(Path(__file__))}
        record['preflight']['stage'] = 'credentials'
        credentials = read_credentials(sys.stdin.fileno())
        os.environ.update(credentials)
        old_streams = (sys.stdout, sys.stderr)
        sys.stdout = RedactedStream(sys.stdout, credentials.values())
        sys.stderr = RedactedStream(sys.stderr, credentials.values())
        sys.path[:0] = [str(LAB / 'scripts'), str(SOURCE)]
        import agentenv_profiler
        from agentenv_profiler.__main__ import main as cli_main
        from agentenv_profiler.config import load_config
        from agentenv_profiler.resources import group_resource_limits
        from agentenv_profiler.cache_control import CacheController
        from formal_runtime import storage_verified
        from preformal_storage import capture_storage
        record['provenance']['import_file'] = str(Path(agentenv_profiler.__file__).absolute())
        if Path(agentenv_profiler.__file__).absolute() != SOURCE / 'agentenv_profiler' / '__init__.py':
            raise ValueError('import_source')
        record['preflight']['stage'] = 'controls'
        record['before'] = snapshot(case)
        before = record['before']
        if (before['errors'] or before['service'].get('ActiveState') != 'active'
                or before['service'].get('MainPID', 0) <= 0
                or before['controls'].get('memory.events') is None):
            raise ValueError('control_snapshot')
        record['preflight']['stage'] = 'native_config'
        config = load_config(config_path)
        validate_config(config, args.mode, manifest['cache_control'])
        if {task.template for task in config.tasks} != {manifest['template_id']}:
            raise ValueError('template_scope')
        record['preflight']['stage'] = 'native_resources'
        group_resource_limits(config).preflight()
        record['preflight']['stage'] = 'native_cache'
        cache = CacheController(config.cache_control, case, origin=time.monotonic(), cgroup_root=GROUP)
        try:
            cache.preflight()
        finally:
            cache.close()
            if (case / 'cache_control.jsonl').exists():
                checked_path(case / 'cache_control.jsonl').chmod(0o644)
        record['preflight']['stage'] = 'native_storage'
        storage = capture_storage([], output=case / 'storage-before.json')
        checked_path(case / 'storage-before.json').chmod(0o644)
        record['storage_checks']['before'] = storage_verified(storage, [])
        if not record['storage_checks']['before']:
            raise ValueError('storage_before')
        # 最后一次校验冻结输入和输出目录，随后只调用一次原生 CLI。
        validate_manifest(manifest, manifest_path, args.mode)
        if digest(manifest_path) != record['manifest_sha256']:
            raise ValueError('manifest_drift')
        pinned = os.fstat(case_fd)
        current = checked_path(case, directory=True).stat()
        if (pinned.st_dev, pinned.st_ino) != (current.st_dev, current.st_ino):
            raise ValueError('case_moved')
        record['preflight'].update(passed=True, stage='passed')
        exit_code = run_cli(cli_main, config_path, case / 'raw', record, sys.stdin.fileno())
        record['status'] = 'completed' if exit_code == 0 else 'failed'
        record['preflight']['stage'] = 'passed'
        try:
            record['created_ids'] = collect_ids(case / 'raw')
            record['summary_ids_complete'] = True
        except Exception as error:
            record['summary_ids_complete'] = False
            record['errors'].append({'phase': 'summary', 'type': type(error).__name__})
        storage = capture_storage(record['created_ids'], output=case / 'storage-after.json')
        checked_path(case / 'storage-after.json').chmod(0o644)
        record['storage_checks']['after'] = storage_verified(storage, record['created_ids'])
        record['storage_verified'] = (record['storage_checks']['before'] and record['storage_checks']['after']
                                      and record.get('summary_ids_complete') is True)
    except BaseException as error:
        record['errors'].append({'phase': 'preflight' if not record['cli']['started'] else 'postflight',
                                 'stage': record['preflight']['stage'], 'type': type(error).__name__})
        if record['cli']['started']:
            record['status'] = 'failed'
        exit_code = 1
    finally:
        if control_fd is not None:
            try:
                if record['before']:
                    record['after'] = snapshot(case)
                    compare_snapshots(record)
                if 'provenance' in record:
                    validate_manifest(manifest, manifest_path, args.mode)
                    record['lab_files_verified_after'] = True
                    record['provenance']['source_sha256_after'] = source_hashes(SOURCE)
                    record['provenance']['config_sha256_after'] = digest(config_path)
                    record['source_unchanged'] = record['provenance']['source_sha256_before'] == record['provenance']['source_sha256_after']
                    record['config_unchanged'] = record['provenance']['config_sha256_before'] == record['provenance']['config_sha256_after']
            except BaseException as error:
                record['errors'].append({'phase': 'finalize', 'type': type(error).__name__})
                exit_code = 1
            try:
                readable_raw(case / 'raw')
            except BaseException as error:
                record['errors'].append({'phase': 'output_permissions', 'type': type(error).__name__})
                exit_code = 1
            if record['cli']['started'] and (record['errors'] or not record.get('controls_restored')
                    or not record.get('service_unchanged') or not record.get('source_unchanged')
                    or not record.get('config_unchanged') or not record.get('summary_ids_complete')
                    or not record['storage_verified'] or not record.get('oom_check_complete')
                    or any(record.get('oom_deltas', {}).values())):
                record['status'] = 'failed'
                exit_code = 1
            record['end'] = clock()
            record['returncode'] = record['cli']['returncode']
            record['exit_code'] = exit_code
            with os.fdopen(control_fd, 'w', encoding='utf-8') as stream:
                json.dump(record, stream, ensure_ascii=False, indent=2, allow_nan=False)
                stream.write('\n')
            os.close(case_fd)
        else:
            os.close(case_fd)
        if old_streams is not None:
            sys.stdout.finish()
            sys.stderr.finish()
            sys.stdout, sys.stderr = old_streams
    return exit_code


if __name__ == '__main__':
    try:
        code = main()
    except BaseException:
        # 无可信结果路径时也不得把异常原文或输入输出到日志。
        code = 2
    raise SystemExit(code)
