#!/usr/bin/env python3
"""Fetch pinned media build inputs into vendor/downloads. Never install packages."""
import argparse
import os
import json
from pathlib import Path
import subprocess
import time
from runtime_tools import sha256

ROOT = Path(__file__).resolve().parents[1]
VENDOR = Path(os.environ.get('RDR2_VENDOR_ROOT', ROOT / 'vendor')).resolve()
# DNS/connect failures, interrupted bodies, timeouts and HTTP framing errors.
RETRYABLE = {5, 6, 7, 16, 18, 28, 52, 55, 56, 92}
RETRYABLE_HTTP = {'408', '429', '500', '502', '503', '504'}


def fetch(name, item, cache, attempts=10):
    path = cache / item['sha256']
    if not path.exists():
        partial = path.with_suffix('.partial')
        # A previous transfer may have finished before setup was interrupted.
        if not partial.exists() or sha256(partial) != item['sha256']:
            # GHCR's documented anonymous public-bottle access; this constant is
            # a public placeholder, not an account token or stored credential.
            headers = ['--header', 'Authorization: Bearer QQ=='] if item['url'].startswith('https://ghcr.io/') else []
            command = ['/usr/bin/curl', '--fail', '--location', '--silent', '--show-error', *headers,
                       '--http1.1', '--proto', '=https', '--proto-redir', '=https',
                       '--connect-timeout', '30', '--retry', '0', '--continue-at', '-',
                       '--write-out', '%{http_code}',
                       '--output', str(partial), item['url']]
            # curl's internal retries discard bytes received by a failed attempt.
            # Separate processes resume interrupted bodies from the latest size.
            for attempt in range(1, attempts + 1):
                size = partial.stat().st_size if partial.exists() else 0
                print(f'Downloading {name}: attempt {attempt}/{attempts}, resuming at {size} bytes', flush=True)
                try:
                    subprocess.run(command, check=True, stdout=subprocess.PIPE, text=True)
                    break
                except subprocess.CalledProcessError as error:
                    retryable = (error.returncode in RETRYABLE or
                                 (error.returncode == 22 and (error.stdout or '').strip() in RETRYABLE_HTTP))
                    if not retryable or attempt == attempts:
                        print(f'Download incomplete: {partial}. Rerun setup to resume.', flush=True)
                        raise
                    time.sleep(min(2 ** (attempt - 1), 8))
        if sha256(partial) != item['sha256']:
            raise ValueError(f'Checksum mismatch: {name}')
        partial.rename(path)
    if sha256(path) != item['sha256']:
        raise ValueError(f'Cached checksum mismatch: {name}')
    print(f'Verified {name}: {path.name}', flush=True)


def main():
    sources = json.loads((ROOT / 'config/media-sources.json').read_text())
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('components', nargs='+', choices=sorted(sources))
    args = parser.parse_args()
    cache = VENDOR / 'downloads'
    cache.mkdir(parents=True, exist_ok=True)
    for name in args.components:
        fetch(name, sources[name], cache)


if __name__ == '__main__':
    main()
