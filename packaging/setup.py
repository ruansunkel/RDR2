#!/usr/bin/env python3
"""Prepare both public app recipes without historical/private host evidence."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import fcntl
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import uuid

from source_build import (ROOT, HERE, KIND, PROFILES, inventory, recipe_inputs,
                          validate_binary, validate_bundle, validate_metadata, validate_probes)
from runtime_tools import audit, sha256

PINS = json.loads((HERE / 'pins.json').read_text())
WORK = ROOT / '.cache/setup'
OUTPUT = ROOT / 'vendor/source-build'


def prerequisites():
    if platform.system() != 'Darwin' or platform.machine() != 'arm64':
        raise ValueError('Setup requires an Apple Silicon Mac running natively on macOS 14+.')
    if int(platform.mac_ver()[0].split('.')[0]) < 14 or sys.version_info < (3, 9):
        raise ValueError('Setup requires macOS 14+ and Python 3.9+.')
    for tool in ['git', 'swift', 'clang', 'clang++', 'make', 'xcrun', 'xcode-select',
                 'lipo', 'otool', 'install_name_tool', 'codesign', 'curl', 'pkgutil', 'cpio']:
        if not shutil.which(tool):
            raise ValueError('Missing build prerequisite: ' + tool + '. Install Apple command-line developer tools first.')
    subprocess.run(['xcode-select', '-p'], check=True, stdout=subprocess.DEVNULL)
    subprocess.run(['xcrun', '--show-sdk-path'], check=True, stdout=subprocess.DEVNULL)
    swift = subprocess.check_output(['swift', '--version'], text=True, stderr=subprocess.STDOUT)
    version = re.search(r'Swift version (\d+)\.(\d+)', swift)
    if not version or tuple(map(int, version.groups())) < (5, 9):
        raise ValueError('Swift 5.9+ is required.')
    if subprocess.run(['/usr/bin/arch', '-x86_64', '/usr/bin/true'],
                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
        raise ValueError('Apple Rosetta is required for Intel configuration/GPU/runtime probes. Install it through macOS, then retry.')
    print('Prerequisites passed: Apple Silicon, macOS 14+, CLT/Swift, Python and Rosetta.', flush=True)


def run(command, env=None, log=None):
    print('Running: ' + ' '.join(map(str, command)), flush=True)
    with (WORK / 'commands.jsonl').open('a') as stream:
        stream.write(json.dumps(list(map(str, command))) + '\n')
    if log:
        print('Log: ' + str(log), flush=True)
        with log.open('w') as stream:
            result = subprocess.run(list(map(str, command)), env=env, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT)
        if result.returncode:
            raise ValueError('Command failed; see ' + str(log))
    else:
        subprocess.run(list(map(str, command)), env=env, cwd=ROOT, check=True)


def checkout(name, repository, revision):
    source = WORK / 'sources' / name
    source.parent.mkdir(parents=True, exist_ok=True)
    if not source.exists():
        with tempfile.TemporaryDirectory(prefix='checkout-', dir=source.parent) as tmp:
            stage = Path(tmp) / name
            run(['git', 'init', '-q', stage])
            run(['git', '-C', stage, 'remote', 'add', 'origin', repository])
            run(['git', '-C', stage, 'fetch', '--depth=1', 'origin', revision])
            run(['git', '-C', stage, 'checkout', '--detach', 'FETCH_HEAD'])
            stage.rename(source)
    head = subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip()
    dirty = subprocess.check_output(['git', '-C', str(source), 'status', '--porcelain', '--untracked-files=all'], text=True).strip()
    if head != revision or dirty:
        raise ValueError('Source checkout differs from its pin: ' + str(source) + '. Move it aside and retry; no reset attempted.')
    return source


def prepare_runtime(stage, logs):
    vendor = stage / 'vendor'
    vendor.mkdir()
    downloads = WORK / 'downloads'
    downloads.mkdir(exist_ok=True)
    (vendor / 'downloads').symlink_to(downloads)
    for name, repo, revision in [
        ('highball', 'https://github.com/gauthierpiarrette/highball.git', PINS['highball_commit']),
        ('highball-engine-r27', 'https://github.com/gauthierpiarrette/highball-engine.git',
         '5d6bbe0c83f4592a8798abba48cc7e8f58feb492')]:
        (vendor / name).symlink_to(checkout(name, repo, revision), target_is_directory=True)
    env = {'PATH': '/usr/bin:/bin:/usr/sbin:/sbin', 'HOME': str(Path.home()),
           'TMPDIR': tempfile.gettempdir(), 'RDR2_VENDOR_ROOT': str(vendor),
           'PYTHONPYCACHEPREFIX': str(WORK / 'python')}
    if os.environ.get('DEVELOPER_DIR'):
        env['DEVELOPER_DIR'] = os.environ['DEVELOPER_DIR']
    def script(name, *args):
        command = [ROOT / 'packaging' / name] if name.endswith('.sh') else [sys.executable, ROOT / 'packaging' / name]
        run(command + list(args), env=env)
    baseline = vendor / 'rdr2-runtime-r27'
    script('prepare-runtime.py', baseline, '--cache', downloads)
    media = ['ffmpeg', 'gstreamer-runtime', 'gstreamer-devel', 'glib-bottle', 'pcre2-bottle', 'gettext-bottle']
    script('fetch-media.py', *media)
    for component, destination in [('ffmpeg', 'ffmpeg-source'), ('glib-bottle', 'glib-2.88.3-bottle'),
                                   ('pcre2-bottle', 'pcre2-bottle'), ('gettext-bottle', 'gettext-bottle')]:
        script('extract-verified.py', component, vendor / destination)
    script('build-ffmpeg.sh')
    framework = vendor / 'GStreamer-1.28.7.framework'
    script('prepare-gstreamer.py', framework)
    runtime = stage / 'result/runtime'
    script('relocate-runtime.py', baseline, runtime, '--gstreamer', framework)
    script('collect-runtime-notices.py', runtime)
    if not audit(runtime):
        raise ValueError('Prepared runtime dependency audit failed')
    with tempfile.TemporaryDirectory(prefix='smoke-', dir=WORK) as tmp:
        run([sys.executable, ROOT / 'packaging/smoke-runtime.py', runtime, Path(tmp) / 'prefix', '--staged-runtime'],
            log=logs / 'runtime-smoke.log')
    return runtime


def prepare_renderers(result, jobs, logs):
    work = WORK / 'renderer'
    for mode in ['control', *PROFILES.values()]:
        run([sys.executable, HERE / 'build.py', '--recipe-build', '--mode', mode, '--work', work, '--jobs', jobs],
            log=logs / (mode + '-build.log'))
    control = work / 'artifacts/control/libMoltenVK.dylib'
    validate_metadata(control.parent, 'control', PINS)
    validate_binary(control.parent, False)
    (result / 'control').mkdir()
    for name in ['libMoltenVK.dylib', 'build.json']:
        shutil.copy2(control.parent / name, result / 'control' / name)
    for profile, mode in PROFILES.items():
        artifact = work / 'artifacts' / mode
        validate_metadata(artifact, mode, PINS)
        validate_binary(artifact, profile == 'current')
        for probe in ['gpu', 'queries']:
            run([sys.executable, HERE / ('probe-' + probe + '.py'), '--work', work,
                 '--candidate-artifact', artifact], log=logs / (mode + '-' + probe + '.log'))
        destination = result / 'renderer' / profile
        destination.mkdir(parents=True)
        for name in ['libMoltenVK.dylib', 'build.json']:
            shutil.copy2(artifact / name, destination / name)
        for name in ['gpu-probe-results.json', 'query-probe-results.json']:
            shutil.copy2(work / 'host-private' / name, destination / name)
        validate_probes(destination, sha256(destination / 'libMoltenVK.dylib'), sha256(control))
    return sha256(control)


def promote(stage, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.is_symlink():
        raise ValueError('Refusing to replace a symlink: ' + str(destination))
    previous = destination.with_name(destination.name + '.previous-' + uuid.uuid4().hex)
    if destination.exists():
        destination.rename(previous)
    try:
        stage.rename(destination)
    except BaseException:
        if previous.exists():
            previous.rename(destination)
        raise
    if previous.exists():
        print('Previous inputs preserved at ' + str(previous), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Check prerequisites without downloads or builds')
    parser.add_argument('--offline', action='store_true', help='Verify/reuse completed setup; never fetch missing inputs')
    parser.add_argument('--rebuild', action='store_true', help='Rebuild public inputs, preserving the previous completed setup')
    parser.add_argument('--jobs', type=int, default=2)
    args = parser.parse_args()
    if args.jobs < 1 or (args.offline and args.rebuild):
        parser.error('Use positive --jobs; --offline and --rebuild are mutually exclusive')
    prerequisites()
    if args.check:
        return
    WORK.mkdir(parents=True, exist_ok=True)
    with (WORK / 'setup.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('Another setup is running in this checkout.')
        if OUTPUT.exists() and not args.rebuild:
            validate_bundle(OUTPUT)
            for profile in PROFILES:
                validate_binary(OUTPUT / 'renderer' / profile, profile == 'current')
            print('Verified existing source-build inputs; no downloads or rebuild needed.')
        elif args.offline:
            raise ValueError('Offline setup is incomplete. Run scripts/setup.sh online first.')
        else:
            inputs = recipe_inputs()
            logs = WORK / ('logs-' + uuid.uuid4().hex)
            logs.mkdir()
            # All mutable preparation inputs are disposable; only pinned download
            # archives, clean checkouts and hash-checked renderer caches are reused.
            with tempfile.TemporaryDirectory(prefix='stage-', dir=WORK) as temporary:
                stage = Path(temporary)
                result = stage / 'result'
                result.mkdir()
                # Runtime/media and renderer preparation share no mutable
                # inputs. Compile while the official media packages download.
                with ThreadPoolExecutor(max_workers=2) as workers:
                    runtime = workers.submit(prepare_runtime, stage, logs)
                    renderer = workers.submit(prepare_renderers, result, args.jobs, logs)
                    runtime.result()
                    control = renderer.result()
                if recipe_inputs() != inputs:
                    raise ValueError('Build scripts or pins changed during setup. Retry with the finished source tree.')
                receipt = {'schema': 1, 'kind': KIND, 'inputs': inputs, 'files': inventory(result),
                           'control_sha256': control, 'gameplay_verified': False,
                           'checks': {'runtime_audit': True, 'runtime_smoke': True, 'renderer_probes': True}}
                (result / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
                validate_bundle(result)
                promote(result, OUTPUT)
        print('Ready: scripts/build.sh --source-built')
        print('Comparison: scripts/build.sh --source-built --without-occlusion-fixes')
        print('New renderer bytes are build/GPU validated; gameplay acceptance remains pending.')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError) as error:
        sys.exit('Setup failed: ' + str(error))
