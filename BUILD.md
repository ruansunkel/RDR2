# Build and validation

For the cleaned local workspace, quit RDR2 and the launcher, then rebuild the
main executable and bundle all accepted rendering fixes with:

```sh
scripts/build.sh
scripts/launch-rdr2.sh --diagnose
scripts/launch-rdr2.sh
```

The output is `dist/RDR2Launcher.app`. This recompiles the Swift launcher and
packages the exact tested renderer retained at `vendor/renderer/current/` with
the baseline runtime at `vendor/rdr2-runtime-r27-portable-v3/`. The pinned driver
contains all three shader workarounds and the allocation/query changes.
`config/accepted-renderer.json` fixes its checksum; mismatched bytes or source
pins are rejected. Staging, signing and integrity checks complete before the
old main app is replaced. The app uses the permanent `RDR2Launcher` data folder
with the `patched` edition. The tested prefix, game library and sign-ins were
migrated there; the earlier folder at that name was archived. See
[the migration record](notes/data-folder-migration-2026-10-27.md).

For a comparison that omits the three captured-shader HiZ workarounds:

```sh
scripts/build.sh --without-occlusion-fixes
open dist/RDR2GraphicsCheck.app
```

This packages `vendor/renderer/without-occlusion/` (pinned mode
`candidate-query-results`), whose renderer contains none of the tree,
foliage/grass or rigid-rock helper code. Its earlier allocation/query changes,
image heaps and argument buffers remain enabled. This is a selective comparison,
not an unmodified upstream driver. Both apps use the same `patched` edition,
permanent data folder, remembered environment and installed game. The build
does not copy, recreate or reset the prefix/game files. Exit the game, Windows
Steam/Rockstar and the launcher before switching apps; an existing Wine/client
session can retain the prior app's loaded renderer.

The comparison defaults to `dist/RDR2GraphicsCheck.app` with a distinct name
and bundle identifier, preserving the regular main app. `--output` overrides
the destination for either profile. `--diagnose` reports whether the three
workarounds are included. Checksums and common/selected source pins are verified;
later unrelated variants need not exist in the older comparison build metadata.
Compiled helper markers must also match the chosen profile. Each app build
still recompiles the launcher and packages a retained renderer binary.

The default build command rebuilds the launcher, not MoltenVK itself. For a
fresh clone, use the public recipe setup below. To modify/recompile
MoltenVK, use the pinned research build/probe workflow under
`experiments/moltenvk-trees/`. Its private evidence and downloaded source/build
inputs have been archived; see [cleanup and recovery](notes/workspace-cleanup-2026-10-27.md).
The remaining sections document runtime reproduction and historical host tests.

The current renderer's
[exact changes](notes/rendering-changes-2026-10-27.md) and
[audited software inventory](notes/build-and-test-software.md) supplement this
original launcher/runtime build guide. The inventory distinguishes local
downloads and bundled libraries from pre-existing Apple tools.

These commands are **build Mac only**. The host receives one `.app`; its normal
workflow uses no Python, Swift, Homebrew, Highball or separately installed Wine.
Apple supplies Rosetta if needed. Steam/Rockstar sign-in and actual game download
remain official client workflows. STATUS.md contains current observed results.

The user clarified that build-Mac launch preparation comes first and the separate
host will test playability later. The 8 GB build VM is therefore allowed to run
Wine/Steam; no minimum-RAM gate prevents bootstrap. No gameplay is inferred from
build success, client startup, fake downloads, ACF files or process presence.

## Fresh-clone setup

Run from the checkout on native Apple Silicon macOS 14+, with Python 3.9+,
Apple command-line developer tools including Swift 5.9+, and Apple Rosetta.
`--check` reports missing prerequisites without installing anything. Developer
tools and Rosetta are build-Mac prerequisites; the finished app needs no compiler
or Python on the playing Mac.

```sh
scripts/setup.sh --check
scripts/setup.sh --jobs 2
scripts/build.sh --source-built
scripts/build.sh --source-built --without-occlusion-fixes
```

The first preparation downloads over 1 GB of pinned inputs, including the
roughly 754 MB GStreamer development package used for license notices, and uses
several GB for extracted sources and builds. Downloads can take longer than
compilation on a slow connection.

The two app outputs remain `dist/RDR2Launcher.app` and
`dist/RDR2GraphicsCheck.app`; use `--output /absolute/path/Name.app` to preserve a
particular existing app. Quit Windows clients and the launcher before switching
app profiles. Setup itself never launches Steam/Rockstar or uses an existing prefix.

Setup fetches the public Highball/engine revisions listed below and verifies all
runtime/media/CMake/CPM archive checksums. It extracts packages without installing
them, builds FFmpeg, prepares the playback dependency closure, relocates the
runtime and collects notices. Renderer compilation runs alongside runtime/media
preparation. `RDR2_VENDOR_ROOT` isolates those preparation tools
inside a temporary setup workspace. No global package manager or Wine is installed.

The renderer builder's `--recipe-build` path supports only `control`,
`candidate-rock-occlusion` and `candidate-query-results`. It verifies base and
dependency commits, tracked/untracked source changes, patch/file hashes, Release
Intel configuration, SDK/compiler, signatures and dependency load paths. Supported
recipe builds use fresh CMake build directories; reused CMake tool trees are
checked against the entire pinned archive, and dependency caches are checked
before configuration as well as afterwards. Other
experimental candidates still require recorded host-control acceptance. Setup
runs allocation/policy and query regression probes against the exact newly built
libraries with disposable HOME directories, and runtime smoke checks in a new
disposable Wine prefix under `.cache/setup/`.

Completed inputs are promoted together to `vendor/source-build/` only after all
checks pass. Its receipt records the build implementation/configuration hashes,
file hashes, permissions and symlinks, toolchain/build metadata and exact-driver
probe results. `--source-built` validates that receipt and both renderer profiles
before packaging. It embeds the receipt and selected probe reports and explicitly
records gameplay as unverified. Historical hashes in `config/accepted-renderer.json`
are never replaced. Default builds without `--source-built` retain their original
exact-hash behavior, including the experimental water build.

```sh
scripts/setup.sh --offline
scripts/build.sh --source-built
scripts/build.sh --source-built --without-occlusion-fixes
```

These offline commands reuse a **completed, verified setup**. Offline mode fails
clearly if setup is incomplete; it does not attempt a partial offline source
bootstrap. Normal setup also reuses valid completed inputs without fetching.
`--rebuild` prepares replacements while preserving the old complete inputs and
apps. On promotion, earlier inputs are retained as `vendor/source-build.previous-*`.
A failed preparation never replaces completed inputs or any app.

Pinned downloads and clean source/renderer build caches live in `.cache/setup/`.
Interrupted runtime/media downloads keep `.partial` files and resume on the next online run;
the completed archive must still match its pinned checksum. Media downloads use
HTTP/1.1 and make up to ten attempts, resuming interrupted transfers from the
latest partial-file size. This avoids losing progress to curl's internal retry
rollback on large GStreamer packages (`curl: (18)` or `(92)`).
If setup stopped with either error, rerun
`scripts/setup.sh --jobs 2`; keep the download cache so it can resume.
If a server refuses range requests or a partial file is corrupt, move that
`.partial` file aside.
A bad cached checksum or changed source tree is rejected; archive names and
checksums are listed in `config/engine-upstream.json` and `config/media-sources.json`.
Move only the named bad cache entry aside, then retry. A stale receipt requires
`scripts/setup.sh --rebuild`. Setup command logs and retained probe/build logs are
under `.cache/setup/`; GPU probe details are under `.cache/setup/renderer/host-private/`.
After a successful setup, `.cache/setup/` can be removed while keeping
`vendor/source-build/` for offline app packaging. Do not remove that cache while
setup is running. Move/remove only `vendor/source-build/` to discard the new
inputs; the historical `vendor/renderer/` and runtime inputs are separate.

The private-development licensing limitations and ad-hoc signing requirements
below still apply. First-run Steam/Rockstar behavior, visual acceptance of new
renderer bytes, clean-host validation and public distribution are separate gates.
See [setup implementation and validation](notes/fresh-clone-build-plan.md).

## Build tools and pinned inputs

Apple Silicon build Mac, macOS 14+, Apple CLT with Swift 5.9+ and Python 3.9+.
Observed toolchain: Swift 6.4 / macOS 27.0.1. The Swift package has no dependencies.
Project caches, sources and outputs stay in `.cache/`, `.build/`, `vendor/`, `dist/`.
No global package manager or Wine installation is performed.

The exact original engine is `x64-crossover26.3-r27` in
`config/engine-upstream.json`; all archives have pinned SHA-256 values. Replacement
media input pins are in `config/media-sources.json`. Upstream code used for build
inspection and the pbzx extractor is pinned as follows:

```sh
git clone https://github.com/gauthierpiarrette/highball.git vendor/highball
git -C vendor/highball checkout cabadb4cfaaad0ece66f7fad2206fdd7a0b41ffb
git clone https://github.com/gauthierpiarrette/highball-engine.git vendor/highball-engine-r27
git -C vendor/highball-engine-r27 checkout 5d6bbe0c83f4592a8798abba48cc7e8f58feb492
```

Do not overwrite existing vendor checkouts; the ones in this workspace are already
present. Review build scripts before executing them. No downloaded installer/script
is run by a curl pipe. The GStreamer packages are **extracted, never installed**.

## Reproduce the runtime

Use new destination paths; preparation/extraction refuses existing destinations.
The original unmodified archive stage is preserved for before/after comparison.

```sh
scripts/preflight.sh
python3 packaging/prepare-runtime.py vendor/rdr2-runtime-r27
python3 packaging/fetch-media.py ffmpeg gstreamer-runtime gstreamer-devel glib-bottle pcre2-bottle gettext-bottle
python3 packaging/extract-verified.py ffmpeg vendor/ffmpeg-source
python3 packaging/extract-verified.py glib-bottle vendor/glib-2.88.3-bottle
python3 packaging/extract-verified.py pcre2-bottle vendor/pcre2-bottle
python3 packaging/extract-verified.py gettext-bottle vendor/gettext-bottle
packaging/build-ffmpeg.sh
python3 packaging/prepare-gstreamer.py vendor/GStreamer-1.28.7.framework
python3 packaging/relocate-runtime.py vendor/rdr2-runtime-r27 vendor/rdr2-runtime-r27-portable-v3 --gstreamer vendor/GStreamer-1.28.7.framework
python3 packaging/collect-runtime-notices.py vendor/rdr2-runtime-r27-portable-v3
```

The official historical GLib formula's bottle contains package version **2.88.2**
with ABI 8801, despite the formula version 2.88.3. Its actual version, exact checksum
and observed load-command versions are retained; no version metadata is falsified.
The PCRE2 and gettext bottles satisfy its actual dependencies. Public GHCR bottle
fetches use the documented anonymous placeholder, with no account credentials.

The original Template GStreamer framework has older media/GLib ABIs than the engine
expects. The portable stage uses the official GStreamer 1.28.7 playback libraries,
matching GLib/PCRE2/libintl and a source-built FFmpeg demux runtime. FFmpeg decoding
for Wine remains in GStreamer's libav plugin. No Wine or graphics translator fork
is introduced. Unused Template renderers, wrapper SDK and alternate MoltenVK are
excluded, including Apple D3DMetal and its alias. DXMT remains in the selected overlay.

`relocate-runtime.py` records every load-command change and before/after checksum.
Short `engine/lib` aliases avoid exceeding upstream Mach-O header padding.
GStreamer helpers are thinned to x86_64 so they load the same Intel library stack
as Wine. Relative DXMT aliases resolve its ntdll/winemac imports to the same engine.
Changes occur only in a new stage and all changed/nested code is re-signed.

Vendor notices and license texts are preserved in `runtime/licenses/`. The mixed
Template libraries, Wine Mono/Gecko/fonts and exact corresponding-source mapping
still require a complete review before public distribution. `REVIEW-PENDING.md`
is retained, and the release gate stays closed. The artifact is for private testing.

## Build a separate transferable app

Keep the current app/prefix untouched while Steam or Rockstar is running. Use a different
output path for the updated transferable app:

```sh
scripts/check.sh
scripts/build.sh --output "$PWD/dist/transfer/RDR2Launcher.app"
packaging/test-relocation.sh dist/transfer/RDR2Launcher.app --wineboot
packaging/package.sh dist/transfer/RDR2Launcher.app --development
(cd dist && shasum -a 256 -c SHA256SUMS)
```

For a UI-only preview, `packaging/build-app.sh --launcher-only` remains available;
that mode does not contain an engine and must not be treated as a working-game app.
An existing output app is backed up. Native release builds use project-local
module caches and SwiftPM's native backend with debug info disabled, avoiding CLT
SwiftBuild dSYM restrictions in this environment. Foundation-only checks run without
XCTest/Xcode. SwiftPM's `--disable-sandbox` changes only its build-tool sandbox.
No macOS Gatekeeper or system security setting is changed.

The build removes unused developer-tool RPATHs from our native executable, creates
a per-file/symlink runtime manifest, audits all Mach-O references and ad-hoc signs
the app. `sign-app.sh` signs nested code inside out, then regenerates runtime hashes
before signing the outer app. Pure resource framework directories without an
umbrella binary are not misidentified as signable code containers.

## Actual relocation and bootstrap checks

`test-relocation.sh` copies the complete bundle to a path containing spaces, uses
`env -i` and a system-only PATH, verifies runtime hashes and optionally starts Wine
in a **new private HOME/prefix**. The smoke test runs Wine version, wineboot, Windows
cmd, media registration, GStreamer/libav discovery and x86_64 `dlopen` checks. It
stops only that disposable prefix's services afterwards. Its build-only C probe
and compiler are not shipped as host prerequisites. The automation sandbox may
require approval for Wine's local socket; no sudo is required.

Build-only actual first-run entry (never point this at another game's prefix):

```sh
dist/transfer/RDR2Launcher.app/Contents/MacOS/RDR2Launcher \
  --bootstrap-steam --data-directory "$PWD/vendor/probes/a-new-bootstrap-test"
```

This uses the same coordinator as the GUI, with a private test HOME and persisted
data directory. It downloads the real Valve HTTPS installer, records its observed
SHA-256, installs it and opens Windows Steam. The upstream recipe supplies no
pinned Steam installer hash; HTTP status, final origin, PE header and size are
checked, while Authenticode is not independently verified. No account output is
logged. Steam's client updater remains official and can take 15–25 minutes.

The **current build session** uses `vendor/probes/native-steam/`; its installed game
and private client data remain there. The user confirmed download completion and
Steam/Rockstar sign-in. The active clients use an earlier runtime bundle, which is
preserved while running. The transferable app contains no copy of this prefix or
its credentials. See notes/evidence/recovery-validation.md for the latest launch result.

## Host workflow and remaining tests

Copy only `dist/transfer/RDR2Launcher.app` or the development archive to the host.
Open the app normally. Choose a persistent game folder, select Install & Play,
sign in within Windows Steam, and add/use the mapped R: library through Steam's
Storage settings. When Steam confirms completion, select Play. Steam → Rockstar →
RDR2 remains the entitlement chain. Complete any EULA/MFA in the official windows.
The actual game uses Vulkan over patched MoltenVK; DXMT serves the launcher UI.

The app uses bundle-relative paths and isolates mutable data under Foundation's
Application Support directory. Steam and game updates never write into the signed
bundle. Fresh-prefix document symlinks are backed up and replaced with local folders
so saves stay with app data. Configuration changes have timestamped backups. The
per-user launch lock and serialized setup prevent concurrent installer operations.
Sync is consistently none to avoid killing services when switching modes; msync
performance tuning remains untested. GStreamer scans only bundled plugins and puts
its registry in app data, preventing accidental host-plugin/cache dependencies.

Repair asks Steam to validate app 1174180. Install uses `steam://install/1174180`;
Play uses `-applaunch 1174180` inside Windows Steam. Steam is authoritative for
ownership, progress and readiness. The app never reads login credentials or marks
the game ready from an ACF file. It does not claim DRM-protected offline play.

The host is unavailable in this session. Finder/Gatekeeper, complete Rockstar/game
launch, controls/FPS, clean-host behavior, actual app replacement and resumed game
downloads remain to be observed. No simulated completion substitutes for these.

## Distribution security and removal

Current signatures are ad-hoc; no valid Developer ID identity was found. No normal
Gatekeeper/notarization claim is made. Public release requires a legitimate
Developer ID identity, independently tested Wine/JIT entitlements, inside-out
signing, notarytool submission using your own keychain profile, ticket stapling,
`codesign --verify --deep --strict`, `spctl --assess` and `xcrun stapler validate`.
Never disable Gatekeeper or remove quarantine recursively as a setup shortcut.

Complete `notes/evidence/acceptance.json` from the template only with real
observations and local reports, including licensing/source review. `package.sh
--release` refuses missing evidence/runtime, invalid signatures, failed assessment
or an absent stapled ticket. Build inputs and commands are reproducible; archive
bytes can vary with signatures, toolchain and metadata. SHA256SUMS identifies the
actual development archive.

Removing/replacing the app leaves `~/Library/Application Support/RDR2Launcher/`
and the chosen Steam library intact. Restore a timestamped app backup to roll back
code; never automatically roll a prefix across incompatible engines. No destructive
reset is provided. Native Steam, unrelated Wine/Doom installations, account data
and macOS security settings were not modified.

## Recover the existing build-Mac installation

The updated GUI accepts `--data-directory` for an existing launcher environment,
and `--remember-environment` persists the selection in the user's default launcher
state directory. No selected absolute path is stored in the signed app. A clean
host with no selection still creates its normal Application Support environment.

```sh
open -n "$PWD/dist/transfer/RDR2Launcher.app" --args \
  --data-directory "$PWD/vendor/probes/native-steam" --remember-environment
```

The same operation is available through Use existing environment in the UI. Choose
the data folder containing prefixes/default, not just steamapps/common. Show game
files reveals an existing RDR2.exe folder without asserting Steam readiness. Missing
remembered folders fail explicitly; switching environments preserves all files and
backs up the small selection configuration. Build-only diagnostic launch-rdr2.sh
selects the known existing project environment when present.

Rockstar's first launch in the recovered environment failed with an unavailable
background service. Its installed service can run when Steam keeps the Wine session
alive. The updated Play path opens Steam first, checks the installed service, starts
it only if registered/stopped, verifies RUNNING, then uses the Steam entitlement
route. This service check does not reinstall anything or reset the prefix.

Initial authentication diagnosis (before the recovery below): user reached Rockstar sign-in and reported
#1.000.7. macOS clock is correct and set to Africa/Johannesburg; this Wine engine
reports Kaliningrad Standard Time at the same UTC+2 offset. An explicit per-process
Johannesburg TZ/TZDIR probe did not change the Windows name. No timezone definitions
or OS settings had been changed at that point. Browser sign-in subsequently worked;
the verified per-prefix correction is described below. No credentials, verification codes or correlation
identifiers are collected in the evidence.

## Verified Rockstar sign-in recovery

The user confirmed browser sign-in worked while Wine returned #1.000.7. The Mac's
clock was correct, but this engine chose Kaliningrad Standard Time for the real
Africa/Johannesburg host. Setting TZ/TZDIR did not change the Windows name. The
three earlier matching UTC+2/no-DST definitions were identified as Kaliningrad,
Libya and Namibia. After backing up the system hive and verifying full registry
copies in HKLM/Software/RDR2Launcher/TimezoneBackups, the definitions were moved
out of Wine's matching list. A fresh query selected South Africa Standard Time.
Restarting the failed Rockstar frontend through Steam then allowed sign-in; the
user confirmed success. No macOS settings, credentials or game files changed.

The native launcher now performs that same narrowly scoped correction only when
the actual host zone is Africa/Johannesburg and Wine reports one of those three conflicting names. It checks
the current-year definitions, verifies every backup before removing any matching
entry, rolls moved entries back on failure, and stores a timestamped system-hive
snapshot/journal outside the app. A persisted pending-operation marker also restores
missing definitions after an interruption before retrying. This uses bundled Wine's registry tool and needs
no Python/compiler on the host. Other host zones and unexpected definitions are
not subjected to this workaround. An engine/prefix refresh can restore the original
zone definitions, so applicability is checked again before a launch.

For build-Mac recovery or restoring the exact moved definitions, the helper is:

```sh
python3 scripts/repair-south-africa-timezone.py --app "$PWD/dist/transfer/RDR2Launcher.app" \
  --data-directory "$PWD/vendor/probes/native-steam"
# Dry run above; --apply changes only the verified timezone entries.
# After closing Windows clients normally, restore original definitions from a specific journal:
python3 scripts/repair-south-africa-timezone.py --app "$PWD/dist/transfer/RDR2Launcher.app" \
  --data-directory "$PWD/vendor/probes/native-steam" --restore /absolute/path/to/recovery.json
```

The helper validates the journal against the selected prefix and allowed backup
namespace; it does not rely on a globally installed wine or the default prefix.
If changing the Mac to another geographic timezone later, restore the original
zone definitions before reusing this workaround's prefix. Backups are never copied
into the app. Public distribution/clean-host/gameplay acceptance remains separate.

Wine desktop/service descendants can keep inherited stdout pipe handles open after
a short command exits. This was observed during recovery queries. Public diagnostic
command responses now use private temporary files and a post-exit snapshot, instead
of waiting for pipe EOF. Files are removed after reading; Steam/Rockstar account
output stays uncollected. A regression check covers a child retaining stdout.
