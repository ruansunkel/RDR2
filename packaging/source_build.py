"""Validation shared by fresh-clone setup and packaging. No acceptance bypass."""
import json
from pathlib import Path
import subprocess

from runtime_tools import sha256

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / 'experiments/moltenvk-trees'
PROFILES = {'current': 'candidate-rock-occlusion', 'without-occlusion': 'candidate-query-results'}
KIND = 'public-pinned-recipe-v1'


def selected_pins(pins, mode):
    if mode == 'control':
        return {key: value for key, value in pins.items() if key != 'candidate'}
    candidate = dict(pins['candidate'])
    candidate['variants'] = {mode: candidate['variants'][mode]}
    return dict(pins, candidate=candidate)


def recipe_inputs():
    # Bind receipts to all source preparation, compiler and probe code as well
    # as configuration. Documentation changes do not invalidate built artifacts.
    files = list((ROOT / 'packaging').glob('*.py')) + list((ROOT / 'packaging').glob('*.sh'))
    files += list((ROOT / 'config').glob('*.json'))
    files += [ROOT / 'scripts' / name for name in ['setup.sh', 'build.sh']]
    files += [HERE / name for name in ['build.py', 'pins.json', 'probe-config.c',
              'probe-gpu.py', 'probe-gpu.c', 'probe-queries.py', 'probe-queries.c']]
    files += list((HERE / 'patches').glob('*.patch'))
    return {str(p.relative_to(ROOT)): sha256(p) for p in sorted(files)}


def inventory(directory):
    result = {}
    for path in sorted(directory.rglob('*')):
        if path.is_symlink():
            if path.readlink().is_absolute() or not path.resolve().is_relative_to(directory.resolve()) or not path.exists():
                raise ValueError('Unsafe source-build link: ' + str(path))
            record = {'link': str(path.readlink())}
        elif path.is_file():
            record = {'sha256': sha256(path), 'mode': path.stat().st_mode & 0o777}
        else:
            continue
        if path == directory / 'receipt.json':
            continue
        result[str(path.relative_to(directory))] = record
    return result


def validate_metadata(artifact, mode, pins):
    metadata = json.loads((artifact / 'build.json').read_text())
    required = {'-DCMAKE_BUILD_TYPE=Release', '-DCMAKE_OSX_ARCHITECTURES=x86_64',
                '-DCMAKE_OSX_DEPLOYMENT_TARGET=14.0', '-DMVK_USE_METAL_PRIVATE_API=OFF',
                '-DMVK_BUILD_SHADER_CONVERTER_TOOL=OFF', '-DMVK_EXCLUDE_CEREAL=OFF',
                '-DMVK_EXCLUDE_SPIRV_TOOLS=OFF', '-DSPIRV_SKIP_TESTS=ON',
                '-DSPIRV_SKIP_EXECUTABLES=ON', '-DJUST_INSTALL_CEREAL=ON',
                '-DCMAKE_EXPORT_COMPILE_COMMANDS=ON'}
    args = metadata.get('configure_arguments', [])
    definitions = {arg for arg in args if arg.startswith('-D')}
    if (metadata.get('build_kind') != KIND or metadata.get('mode') != mode or
            metadata.get('architecture') != 'x86_64' or definitions != required or
            metadata.get('engine_id') != pins['engine_id'] or
            metadata.get('source_commit') != pins['moltenvk']['commit'] or
            metadata.get('highball_commit') != pins['highball_commit'] or
            selected_pins(metadata['pins'], mode) != selected_pins(pins, mode) or
            metadata.get('sha256') != sha256(artifact / 'libMoltenVK.dylib') or
            any(not metadata.get(key) for key in ['clang', 'sdk', 'sdk_version', 'dependencies']) or
            metadata.get('game_launch_verified') is not False or metadata.get('visual_fix_verified') is not False):
        raise ValueError('Source-build metadata differs from the supported recipe')
    for line in ['useMTLHeap: 1', 'useMetalArgumentBuffers: 1', 'useMetalPrivateAPI: 0']:
        if line not in metadata.get('configuration_probe', '').splitlines():
            raise ValueError('Source-build configuration differs: ' + line)
    return metadata


def validate_probes(artifact, driver, control):
    allocations = json.loads((artifact / 'gpu-probe-results.json').read_text())
    expected = {'control': False, 'candidate-off': False, 'candidate-on': True,
                'candidate-bundle-on': True, 'candidate-bundle-off': False,
                'candidate-symlink-policy-on': True, 'candidate-env-overrides-bundle': False}
    if (len(allocations) != 7 or {r.get('run') for r in allocations} != set(expected) or
            any(r.get('exit') != 0 or r.get('marker_present') is not expected[r['run']] or
                r.get('probe_source_sha256') != sha256(HERE / 'probe-gpu.c') or
                r.get('dylib_sha256') != (control if r['run'] == 'control' else driver) or
                (r['run'] != 'control' and (r.get('policy_marker_seen') is not True or
                 r.get('argument_buffer_configuration_matches') is not True)) for r in allocations)):
        raise ValueError('Source-build allocation/policy GPU checks differ')
    queries = json.loads((artifact / 'query-probe-results.json').read_text())
    if (len(queries) != 2 or {r.get('run') for r in queries} != {'control', 'candidate'} or
            any(r.get('probe_source_sha256') != sha256(HERE / 'probe-queries.c') or
                r.get('dylib_sha256') != (control if r['run'] == 'control' else driver) or
                (r['run'] == 'candidate' and (r.get('exit') != 0 or r.get('regression_passed') is not True)) or
                (r['run'] == 'control' and (r.get('exit') != 3 or r.get('baseline_bug_reproduced') is not True))
                for r in queries)):
        raise ValueError('Source-build query GPU checks differ')


def validate_bundle(directory):
    receipt = json.loads((directory / 'receipt.json').read_text())
    if (receipt.get('schema') != 1 or receipt.get('kind') != KIND or
            receipt.get('gameplay_verified') is not False or
            receipt.get('inputs') != recipe_inputs() or receipt.get('files') != inventory(directory) or
            receipt.get('checks') != {'runtime_audit': True, 'runtime_smoke': True, 'renderer_probes': True}):
        raise ValueError('Source-build receipt is stale, incomplete or its files changed; rerun scripts/setup.sh')
    pins = json.loads((HERE / 'pins.json').read_text())
    control = receipt['control_sha256']
    metadata = validate_metadata(directory / 'control', 'control', pins)
    if control != metadata['sha256']:
        raise ValueError('Source-build control differs from the GPU baseline')
    for profile, mode in PROFILES.items():
        artifact = directory / 'renderer' / profile
        metadata = validate_metadata(artifact, mode, pins)
        validate_probes(artifact, metadata['sha256'], control)
    if sha256(directory / 'runtime/frameworks/libMoltenVK.dylib') != pins['moltenvk']['reference_dylib_sha256']:
        raise ValueError('Source-build runtime baseline differs')
    return receipt


def validate_binary(artifact, occlusion):
    library = artifact / 'libMoltenVK.dylib'
    if subprocess.check_output(['/usr/bin/lipo', '-archs', str(library)], text=True).split() != ['x86_64']:
        raise ValueError('Source-built renderer is not Intel-only')
    subprocess.run(['/usr/bin/codesign', '--verify', '--strict', str(library)], check=True)
    strings = subprocess.check_output(['/usr/bin/strings', '-a', str(library)], text=True)
    for name in ['TREE', 'FOLIAGE', 'ROCK']:
        if ('RDR2_MVK_' + name + '_HIZ_BYPASS' in strings) != occlusion:
            raise ValueError('Source-built renderer helper profile differs')
    deps = subprocess.check_output(['/usr/bin/otool', '-L', str(library)], text=True)
    for line in deps.splitlines()[2:]:
        if not line.strip().startswith(('/System/Library/', '/usr/lib/')):
            raise ValueError('Outside dependency in source-built renderer')
