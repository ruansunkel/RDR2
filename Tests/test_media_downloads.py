"""Interrupted media transfers retain bytes until a verified archive is complete."""
import contextlib
import hashlib
import importlib.util
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'packaging'))
SPEC = importlib.util.spec_from_file_location('fetch_media', ROOT / 'packaging/fetch-media.py')
media = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(media)


class MediaDownloadTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.cache = Path(temporary.name)
        self.payload = b'first second third'
        self.item = {'url': 'https://example.invalid/media.pkg',
                     'sha256': hashlib.sha256(self.payload).hexdigest()}
        self.archive = self.cache / self.item['sha256']
        self.partial = self.archive.with_suffix('.partial')
        output = contextlib.redirect_stdout(io.StringIO())
        output.__enter__()
        self.addCleanup(output.__exit__, None, None, None)

    def test_multiple_interruptions_resume_latest_bytes_then_verify(self):
        self.partial.write_bytes(b'first')
        sizes = []

        def transfer(command, **kwargs):
            sizes.append(self.partial.stat().st_size)
            # The transport contract must preserve existing bytes on each retry.
            self.assertIn('--http1.1', command)
            self.assertEqual(command[command.index('--continue-at') + 1], '-')
            self.assertEqual(command[command.index('--retry') + 1], '0')
            with self.partial.open('ab') as stream:
                stream.write([b' ', b'second ', b'third'][len(sizes) - 1])
            if len(sizes) < 3:
                raise subprocess.CalledProcessError(18, command, output='206')

        with patch.object(media.subprocess, 'run', side_effect=transfer), patch.object(media.time, 'sleep'):
            media.fetch('fixture', self.item, self.cache)
        self.assertEqual(sizes, [5, 6, 13])
        self.assertEqual(self.archive.read_bytes(), self.payload)
        self.assertFalse(self.partial.exists())

    def test_exhausted_retries_leave_bytes_for_next_setup_run(self):
        def interrupted(command, **kwargs):
            with self.partial.open('ab') as stream:
                stream.write(b'x')
            raise subprocess.CalledProcessError(18, command)

        with patch.object(media.subprocess, 'run', side_effect=interrupted) as run, \
                patch.object(media.time, 'sleep') as sleep:
            with self.assertRaises(subprocess.CalledProcessError):
                media.fetch('fixture', self.item, self.cache, attempts=3)
        self.assertEqual(run.call_count, 3)
        self.assertEqual(sleep.call_count, 2)
        self.assertEqual(self.partial.read_bytes(), b'xxx')
        self.assertFalse(self.archive.exists())

    def test_transient_http_status_is_retried(self):
        def transfer(command, **kwargs):
            if not self.partial.exists():
                self.partial.touch()
                raise subprocess.CalledProcessError(22, command, output='503')
            self.partial.write_bytes(self.payload)

        with patch.object(media.subprocess, 'run', side_effect=transfer) as run, \
                patch.object(media.time, 'sleep'):
            media.fetch('fixture', self.item, self.cache)
        self.assertEqual(run.call_count, 2)
        self.assertEqual(self.archive.read_bytes(), self.payload)

    def test_permanent_http_tls_and_range_errors_fail_immediately(self):
        for code, status in [(22, '404'), (60, '000'), (33, '200')]:
            with self.subTest(code=code), \
                    patch.object(media.subprocess, 'run', side_effect=subprocess.CalledProcessError(
                        code, ['curl'], output=status)) as run, \
                    patch.object(media.time, 'sleep') as sleep:
                with self.assertRaises(subprocess.CalledProcessError):
                    media.fetch('fixture', self.item, self.cache)
                self.assertEqual(run.call_count, 1)
                sleep.assert_not_called()

    def test_successful_transfer_with_bad_checksum_is_not_promoted(self):
        def corrupt(command, **kwargs):
            self.partial.write_bytes(b'corrupt transfer')

        with patch.object(media.subprocess, 'run', side_effect=corrupt), self.assertRaises(ValueError):
            media.fetch('fixture', self.item, self.cache)
        self.assertFalse(self.archive.exists())
        self.assertEqual(self.partial.read_bytes(), b'corrupt transfer')

    def test_completed_files_are_verified_without_network(self):
        for path in [self.partial, self.archive]:
            with self.subTest(path=path), patch.object(media.subprocess, 'run') as run:
                path.write_bytes(self.payload)
                media.fetch('fixture', self.item, self.cache)
                run.assert_not_called()
                self.assertEqual(self.archive.read_bytes(), self.payload)
        self.archive.write_bytes(b'corrupted cache')
        with patch.object(media.subprocess, 'run') as run, self.assertRaises(ValueError):
            media.fetch('fixture', self.item, self.cache)
        run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
