# Fresh-clone build setup — implementation and validation

Implemented 2026-11-03. The original checklist below records the scope.

## Supported workflow

```sh
scripts/setup.sh --check
scripts/setup.sh --jobs 2
scripts/build.sh --source-built
scripts/build.sh --source-built --without-occlusion-fixes
```

Setup prepares pinned public inputs in `.cache/setup/` and promotes only a
complete validated set to `vendor/source-build/`. Runtime/media preparation and
renderer compilation run independently. No retained runtime, private GPU capture,
historical control app, account, game or existing prefix is an input.

The supported recipe build path is limited to the baseline control and the two
public app recipes. Research candidates retain their host-control evidence gate.
Fresh CMake build directories prevent modified incremental outputs or cached
compiler flags from being re-labelled as source builds. Reused source/dependency
checkouts and extracted CMake files are verified. Runtime smoke tests use a new
disposable prefix; allocation/policy/query probes use disposable HOME directories.

`packaging/source_build.py` validates receipts bound to implementation/configuration
hashes, selected recipe pins, compiler/SDK and configuration, exact renderer/control
bytes, probe results, and the full runtime/artifact file, permission and symlink
inventory. Packaging requires `--source-built`, embeds this provenance and marks
new bytes as gameplay unverified. The historical exact-hash path is preserved.
There is no general skip-verification flag or edit to accepted binary hashes.

A completed setup can be verified with `scripts/setup.sh --offline`; both app
build commands then work offline. Missing offline inputs fail without fetching.
Interrupted runtime/media downloads resume and are checksum-verified before use. `--rebuild`
stages replacements and preserves previous completed inputs. Concurrent setup or
packaging during setup is rejected. See [full prerequisites and recovery](../BUILD.md#fresh-clone-setup).

## Validation record — 2026-11-03

- Apple Silicon/macOS, developer tools, Python and Intel execution prerequisites passed.
- 33 Python regression checks passed, including changed selected patches, dependency
  revisions, compiler flags, artifact/control/probe hashes, failed/missing GPU cases,
  stale receipt inventories/permissions, corrupt cached downloads, failed-promotion
  rollback and the experimental control gate.
- All 18 Swift core checks passed.
- Interrupted public media downloads were retained and resumed; concurrent setup
  and packaging attempts were correctly rejected. A real cached FFmpeg archive
  corrupted in an isolated cache was rejected, then passed after restoring pinned
  bytes. The large official development package was completed using parallel HTTP
  range requests and checked against its original full-archive SHA-256.
- Both renderer recipes compiled with Apple clang 21.0.0 and SDK 27.0, and each
  passed all seven native allocation/policy comparisons plus the query regression
  (known baseline failure reproduced; candidate passed).
- Full public preparation completed and promoted `vendor/source-build/`. The
  baseline runtime passed a 152-Mach-O dependency audit, fresh private-prefix Wine
  initialization, Windows command/media registration, bundled GStreamer/libav
  discovery and dynamic media-library loading.
- A clean source copy began without legacy `vendor/`, `.build/` or `dist/` inputs.
  After copying only the newly prepared `vendor/source-build/` receipt set into
  it, `scripts/setup.sh --offline` and both `--source-built` app commands passed
  with cold Swift caches and external output paths. Normal repeated setup also
  verified the completed inputs without fetching or rebuilding. Public dependency
  preparation was tested separately in the initially empty setup workspace.
- Both resulting apps passed deep/strict signatures, runtime inventories, correct
  renderer/data-folder diagnostics and relocation to paths containing spaces with
  a system-only PATH. Each app's static audit checked 153 Mach-O files with no
  failures. Outputs are `dist/fresh-clone/RDR2Launcher.app` and
  `dist/fresh-clone/RDR2GraphicsCheck.app`; existing main/comparison apps were preserved.
- App packaging rejected an appended byte in an isolated source artifact while
  preserving the existing app's signature seal. The original test input was
  restored and its original hash verified. No game or client was launched.

The completed setup run is logged in `.cache/setup/final-setup.log`; compiler,
runtime smoke and GPU logs are in `.cache/setup/logs-1bcec46f77504d87b8ffc79e7d8c00f7/`.
Relocation and real cache/artifact rejection reports are in `.cache/setup/`.

These are newly compiled development artifacts, tested on this M1 Max with SDK
27.0. Deployment targets are 14.0; execution on older macOS versions was not tested.
Their exact renderer SHA-256 values are:

| Artifact | SHA-256 |
| --- | --- |
| Baseline control | `c2c4578d1028e2a473fe8b0e430e7314b1d7641e798a4c26efb3a1ef37cfb46d` |
| Regular app | `d83625e11736e9304acd32d4d8ad3820ca88d0ebfddcbe4e5fd55d6c07471aaa` |
| Graphics comparison | `c8845b4dac3c62590013b905027bc37dc99084beb6db30a83eaa9444b6be2e1b` |

First-run client setup, gameplay acceptance of these newly compiled bytes and
clean-host distribution remain separate checks. Public licensing/source review
and Developer ID/notarization remain unresolved release requirements.

---

## Original limitation (before implementation)

`scripts/build.sh` rebuilds the Swift launcher and packages already staged local
inputs. It does not download or prepare them. It requires:

- `vendor/rdr2-runtime-r27-portable-v3/`: the portable baseline runtime.
- `vendor/renderer/current/`: the accepted renderer with all three workarounds.
- `vendor/renderer/without-occlusion/`: the comparison renderer, when requested.

Runtime reproduction steps exist in `BUILD.md`. Pinned MoltenVK sources, patches
and build/probe tools exist under `experiments/moltenvk-trees/`. Two gaps prevent
these pieces being a supported fresh-clone workflow:

- Candidate compilation currently requires local recorded host-control
  acceptance, including files and app paths unavailable in a fresh checkout.
- Packaging requires the exact historical tested renderer hashes in
  `config/accepted-renderer.json`. A new compiler, SDK, source path or signing
  operation may produce different bytes despite using the same source recipe.

## Original implementation checklist

1. **Add a setup entry point.** Proposed name: `scripts/setup.sh` (not currently
   available). Check Apple Silicon/macOS support, Apple command-line developer
   tools, Python and the requirements for Intel GPU probes. Report missing
   prerequisites clearly. Keep downloaded tools, sources and caches local to
   the project; do not install a global package manager or Wine.
2. **Prepare the portable runtime.** Orchestrate the existing pinned Highball
   checkouts, runtime/media downloads, safe extraction, FFmpeg build, GStreamer
   preparation, relocation and notice collection. Verify archive checksums and
   exact source revisions. Produce the current baseline runtime layout. Keep
   excluded components excluded and preserve required licenses/provenance.
3. **Build both renderer recipes.** Produce `candidate-rock-occlusion` for the
   regular app and `candidate-query-results` for the comparison app. Both retain
   the common allocation/query changes; only the first includes the three HiZ
   workarounds. Verify base revision, dependency revisions, patch checksums,
   modified/added source hashes, architecture and build configuration. Record
   the actual compiler/SDK, commands and resulting binary hashes.
4. **Separate compilation from gameplay acceptance.** Refactor the supported
   pinned-recipe build path so it does not require this machine's private
   control report, signed diagnostic app or capture files. Retain the distinct
   research workflow's acceptance checks for experimental variants. Successful
   compilation must not mark a renderer as gameplay verified or claim that a
   historical user test covered newly compiled bytes.
5. **Support validated local artifacts in packaging.** Keep the exact-hash path
   for the retained tested binaries. Define a separate source-build receipt
   bound to the selected source recipe, dependencies, toolchain, configuration,
   produced bytes and current verification results. Package locally built
   artifacts only through that validated path. Do not silently overwrite the
   historical accepted hashes, accept an arbitrary replacement library by
   regenerating metadata, or introduce a blanket skip-verification option.
6. **Run checks against the produced artifacts.** Verify dynamic dependencies,
   configuration, signatures and runtime inventory. Check that the regular
   binary includes all three helpers and the comparison binary includes none.
   Run applicable allocation/policy and query GPU probes against the exact new
   binaries. Keep probe logs/state in disposable setup directories rather than
   requiring a user's existing Application Support folder. Keep host gameplay
   acceptance separate and explicitly pending until tested.
7. **Make setup repeatable and recoverable.** Reuse only verified cache entries,
   support retry after interrupted downloads/builds, and stage replacements
   before promotion. Preserve working apps and existing inputs on failure.
   Never touch Wine prefixes, game libraries, saves or client/account state.
   Derive paths from the checkout rather than a username or the old archive.
8. **Document the supported sequence.** Once implemented and tested, update
   `BUILD-AND-RUN.md`, `BUILD.md` and `README.md` with the real setup command,
   prerequisites, both build options, cache cleanup and recovery instructions.
   Continue to distinguish running a complete app from building it from source.

## Acceptance checks

- Start from a clean checkout with no `vendor/`, `dist/`, build caches or
  access to the existing external archive. Fetch the required public inputs
  and produce both apps using only the documented commands.
- Run again with verified local inputs and confirm the documented offline
  rebuild path works. Exercise an interrupted setup and a corrupted cached
  input; verify safe retry or clear rejection without losing a working app.
- Confirm packaging validates new source-built bytes without treating them as
  the historical tested binaries. Reject wrong source/patch/dependency pins,
  changed artifact bytes, and mismatched comparison/helper profiles.
- Pass the repository checks, both app diagnostics, dependency/signature/runtime
  checks and the applicable native GPU probes. Record exact artifacts/results.
- Confirm setup/build does not create or alter an Application Support prefix
  or require Steam/Rockstar credentials or game files.
- Separately test first-run setup and gameplay on a new Mac when available.
  That validates the finished app's Wine/Steam/client workflow, beyond the
  fresh-clone build acceptance above.

Running a finished app does not require the repository, `vendor/` or developer tools.
