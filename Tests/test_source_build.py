"""A local receipt binds new bytes to recipes and actual probe outcomes."""
import copy
import contextlib
import io
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'packaging'))
import source_build as source
from runtime_tools import sha256

SPEC = importlib.util.spec_from_file_location('fresh_setup', ROOT / 'packaging/setup.py')
setup = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(setup)


class SourceBuildTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.pins = json.loads((source.HERE / 'pins.json').read_text())
        self.artifact = self.directory / 'artifact'
        self.artifact.mkdir()
        (self.artifact / 'libMoltenVK.dylib').write_bytes(b'new renderer bytes')
        self.driver = sha256(self.artifact / 'libMoltenVK.dylib')
        self.control = 'baseline-hash'
        expected = {'control': False, 'candidate-off': False, 'candidate-on': True,
                    'candidate-bundle-on': True, 'candidate-bundle-off': False,
                    'candidate-symlink-policy-on': True, 'candidate-env-overrides-bundle': False}
        self.allocations = [{'run': label, 'exit': 0, 'marker_present': enabled,
                             'policy_marker_seen': True, 'argument_buffer_configuration_matches': True,
                             'dylib_sha256': self.control if label == 'control' else self.driver,
                             'probe_source_sha256': sha256(source.HERE / 'probe-gpu.c')}
                            for label, enabled in expected.items()]
        self.queries = [{'run': label, 'exit': 3 if label == 'control' else 0,
                         'baseline_bug_reproduced': label == 'control', 'regression_passed': label == 'candidate',
                         'dylib_sha256': self.control if label == 'control' else self.driver,
                         'probe_source_sha256': sha256(source.HERE / 'probe-queries.c')}
                        for label in ['control', 'candidate']]

    def probes(self):
        (self.artifact / 'gpu-probe-results.json').write_text(json.dumps(self.allocations))
        (self.artifact / 'query-probe-results.json').write_text(json.dumps(self.queries))
        source.validate_probes(self.artifact, self.driver, self.control)

    def test_probes_require_exact_new_driver_control_and_sources(self):
        self.probes()
        for rows, field in [(self.allocations, 'dylib_sha256'), (self.queries, 'dylib_sha256'),
                            (self.allocations, 'probe_source_sha256'), (self.queries, 'probe_source_sha256')]:
            previous = rows[0][field]
            rows[0][field] = 'different'
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.probes()
            rows[0][field] = previous

    def test_failed_or_missing_gpu_cases_are_rejected(self):
        self.allocations[2]['exit'] = 1
        with self.assertRaises(ValueError):
            self.probes()
        self.allocations[2]['exit'] = 0
        self.queries[1]['regression_passed'] = False
        with self.assertRaises(ValueError):
            self.probes()
        self.queries.pop()
        with self.assertRaises(ValueError):
            self.probes()

    def test_receipt_cannot_claim_gameplay_or_hide_changed_files(self):
        receipt = {'schema': 1, 'kind': source.KIND, 'gameplay_verified': False,
                   'inputs': source.recipe_inputs(), 'files': source.inventory(self.directory),
                   'checks': {'runtime_audit': True, 'runtime_smoke': True, 'renderer_probes': True}}
        path = self.directory / 'receipt.json'
        for mutation in ['gameplay', 'file', 'recipe', 'checks']:
            modified = copy.deepcopy(receipt)
            if mutation == 'gameplay': modified['gameplay_verified'] = True
            elif mutation == 'file': modified['files'] = {}
            elif mutation == 'recipe': modified['inputs'] = {}
            else: modified['checks']['runtime_smoke'] = False
            path.write_text(json.dumps(modified))
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                source.validate_bundle(self.directory)

    def test_inventory_rejects_escape_and_binds_permissions(self):
        original = source.inventory(self.directory)
        library = self.artifact / 'libMoltenVK.dylib'
        library.chmod(0o755)
        self.assertNotEqual(original, source.inventory(self.directory))
        (self.directory / 'escape').symlink_to('/tmp')
        with self.assertRaises(ValueError):
            source.inventory(self.directory)

    def test_failed_promotion_restores_previous_inputs(self):
        output = self.directory / 'prepared'
        output.mkdir()
        (output / 'working').write_text('preserve me')
        with self.assertRaises(FileNotFoundError):
            setup.promote(self.directory / 'missing-stage', output)
        self.assertEqual((output / 'working').read_text(), 'preserve me')

    def test_recipe_build_does_not_disable_experimental_control_gate(self):
        script = source.HERE / 'build.py'
        spec = importlib.util.spec_from_file_location('recipe_builder', script)
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        with patch.object(sys, 'argv', [str(script), '--recipe-build', '--mode', 'candidate-pass-safe-occlusion',
                                       '--work', str(self.directory / 'work')]):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                builder.main()
        with self.assertRaises(ValueError):
            builder.require_control(None, self.directory)
        with patch.object(sys, 'argv', [str(script), '--recipe-build', '--mode', 'candidate-rock-occlusion',
                                       '--prepare-only', '--work', str(self.directory / 'work')]), \
                patch.object(builder, 'require_control') as gate, \
                patch.object(builder, 'prepare_source', return_value=self.directory):
            with contextlib.redirect_stdout(io.StringIO()):
                builder.main()
            gate.assert_not_called()

    def test_metadata_binds_selected_patches_dependencies_flags_and_bytes(self):
        mode = source.PROFILES['current']
        metadata = {'build_kind': source.KIND, 'mode': mode, 'architecture': 'x86_64',
                    'engine_id': self.pins['engine_id'], 'source_commit': self.pins['moltenvk']['commit'],
                    'highball_commit': self.pins['highball_commit'], 'pins': copy.deepcopy(self.pins),
                    'sha256': self.driver, 'clang': 'Apple clang fixture', 'sdk': '/sdk', 'sdk_version': '14.0',
                    'dependencies': 'system libraries', 'game_launch_verified': False, 'visual_fix_verified': False,
                    'configuration_probe': 'useMTLHeap: 1\nuseMetalArgumentBuffers: 1\nuseMetalPrivateAPI: 0\n',
                    'configure_arguments': ['cmake', '-DCMAKE_BUILD_TYPE=Release',
                        '-DCMAKE_OSX_ARCHITECTURES=x86_64', '-DCMAKE_OSX_DEPLOYMENT_TARGET=14.0',
                        '-DMVK_USE_METAL_PRIVATE_API=OFF', '-DMVK_BUILD_SHADER_CONVERTER_TOOL=OFF',
                        '-DMVK_EXCLUDE_CEREAL=OFF', '-DMVK_EXCLUDE_SPIRV_TOOLS=OFF',
                        '-DSPIRV_SKIP_TESTS=ON', '-DSPIRV_SKIP_EXECUTABLES=ON',
                        '-DJUST_INSTALL_CEREAL=ON', '-DCMAKE_EXPORT_COMPILE_COMMANDS=ON']}
        path = self.artifact / 'build.json'
        path.write_text(json.dumps(metadata))
        source.validate_metadata(self.artifact, mode, self.pins)
        for mutation in ['patch', 'dependency', 'flags', 'bytes', 'profile']:
            modified = copy.deepcopy(metadata)
            if mutation == 'patch': modified['pins']['candidate']['variants'][mode]['patches'][0]['sha256'] = 'wrong'
            elif mutation == 'dependency': modified['pins']['dependencies']['SPIRV-Cross'] = 'wrong'
            elif mutation == 'flags': modified['configure_arguments'].append('-DCMAKE_CXX_FLAGS=-DUNEXPECTED')
            elif mutation == 'bytes': modified['sha256'] = 'historical-hash'
            else: modified['mode'] = source.PROFILES['without-occlusion']
            path.write_text(json.dumps(modified))
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                source.validate_metadata(self.artifact, mode, self.pins)

    def test_download_cache_corruption_is_rejected_without_network(self):
        spec = importlib.util.spec_from_file_location('cache_builder', source.HERE / 'build.py')
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        cached = self.directory / 'download'
        cached.write_bytes(b'verified fixture')
        expected = sha256(cached)
        builder.fetch('https://example.invalid/pinned', cached, expected)
        cached.write_bytes(b'corrupted')
        with self.assertRaises(ValueError):
            builder.fetch('https://example.invalid/pinned', cached, expected)


if __name__ == '__main__':
    unittest.main()
