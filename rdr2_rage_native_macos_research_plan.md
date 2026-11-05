# RDR2 / RAGE Native Apple Silicon Research — Implementation Plan

**Status:** Proposed research plan  
**Date:** 5 November 2026  
**Target:** Apple Silicon Mac (initial validation on an M1 Max)  
**Working name:** `rage-metal-lab`  
**Approach:** Black-box observation → verified graphics capture → independent native Metal rendering prototype → selective engine-behavior research

## 1. Executive summary

The long-term question is whether parts of the RAGE engine used by Red Dead Redemption 2 (RDR2) can be independently reimplemented to execute natively on ARM64 macOS and use Metal directly. **This plan does not assume that a complete playable native RDR2 port is feasible or achievable by an individual.** The first concrete outcome is a small, independently written Metal renderer whose design is informed by *observable* RDR2 rendering behavior.

Because the game already runs in an existing Wine/Rosetta/MoltenVK-based environment, that working installation is a valuable reference. The investigation should preserve it unmodified. In particular, the first milestone is **not** “decompile RAGE”; it is to determine whether meaningful GPU workloads can be captured and understood, and to establish a native renderer that can be measured and debugged.

**Primary goal (research MVP):** A standalone ARM64 macOS executable that renders an original test scene through Metal, reproducing a selected *rendering technique* observed in RDR2 (such as terrain batching, material binding, culling, or distance-dependent object visibility), with repeatable captures and performance measurements.

**Stretch goal:** Replay an appropriately scoped, permitted Vulkan trace from a game session using a compatible Vulkan implementation. This is a separate feasibility experiment, **not** an assumption or a prerequisite for the native Metal renderer. A Vulkan replay is also not automatically a native Metal engine port.

## 2. Research scope and boundaries

### In scope

- Study publicly observable Vulkan calls, resource lifetimes, render pass ordering, draw/dispatch patterns, and Metal GPU behavior.
- Instrument a **separate copy or isolated configuration** of the already-owned, already-working game, without altering its executables or bypassing entitlement checks.
- Develop a portable instrumentation workflow, using a synthetic Vulkan sample to validate tools before touching RDR2.
- Write independent ARM64 C++ code with a Metal backend, synthetic assets, and deterministic test scenes.
- Document behavior as facts, hypotheses, confidence levels, and reproducible test results.
- Optionally examine executable structure and disassembly where permitted, keeping implementation independent and avoiding source-code copying.

### Out of scope for the initial project

- A complete playable native RDR2 or RAGE replacement.
- DRM removal, authentication bypass, or modified game distribution.
- Publishing or redistributing proprietary game binaries, decrypted assets, extracted shaders, proprietary traces, or substantial decompiled code.
- Claiming a reimplementation is equivalent to RAGE from frame-rate results on unrelated workloads.

### Legal and research hygiene

Ownership of a Steam license does not itself grant rights to redistribute game code or assets, or evade technological protection measures. Confirm applicable local law and contractual terms before any invasive binary analysis or asset extraction. Keep captured content local and private. Use original synthetic scenes, textures, meshes and shaders in the public research repository. Treat Ghidra output and traces as restricted research artifacts, not reusable source code. Prefer a **clean-room discipline**: behavioral observations/specification are separated from original implementation code, and the independent renderer is authored from that specification.

## 3. Target architecture

### Reference environment (existing game)

```text
RDR2 (Windows x86-64)
    → Rosetta / Wine compatibility stack
    → Wine Vulkan plumbing
    → MoltenVK or the graphics backend verified in the working install
    → Metal → Apple GPU
```

**Verify the actual pipeline during discovery.** Do not assume a specific loader, translation bridge, renderer, or layer interface solely because the game launches. Record whether the game is configured to use Vulkan rather than DirectX 12.

### Research workflow

```text
Reference gameplay scenario (fixed location, view, settings)
    ├── Baseline logging: frame times, memory, stability, screenshots
    ├── Vulkan API capture (only if the layer can be loaded)
    └── Host Metal trace / GPU inspection (if accessible)
                   ↓
      Evidence & behavior specification
                   ↓
       Independent ARM64 C++ renderer
                   ↓
            Metal / Metal-cpp
                   ↓
     Synthetic scene and reproducible tests
                   ↓
  Fidelity, correctness and performance report
```

Keep these three tracks independent:

1. **Observation:** understand behavior of the original runtime.
2. **Reimplementation:** write new native code using documented behavior and public APIs.
3. **Optional executable analysis:** locate subsystem boundaries and validate hypotheses; do not make this a blocking dependency for the renderer MVP.

## 4. Toolchain and development environment

| Area | Preferred tool | Purpose |
|---|---|---|
| Native development | Xcode 27, Apple Clang, CMake, Ninja | Build and debug ARM64 macOS code |
| Graphics | Metal / Metal-cpp | Native rendering backend |
| GPU analysis | Xcode GPU tools; `gpucapture` / `gpudebug` if installed | Inspect GPU commands, resources and timings |
| Vulkan validation | LunarG Vulkan SDK and `vulkaninfo` | Validate a known-good Vulkan test application and layers |
| Vulkan capture | LunarG GFXReconstruct | API recording, trace metadata and conditional replay |
| Optional static analysis | Ghidra | Explore native executable boundaries/functions where permitted |
| C++ debugging | LLDB | Debug only independent/native code |
| Data analysis | Python, JSON, CSV | Parse metadata, compare benchmark output, generate reports |
| Documentation | Markdown, Git | Evidence log, checklists, decisions |

Apple's Game Porting Toolkit 4 and `metal-cpp` samples are useful **porting references**, but tools designed for a developer who has engine source code do not automatically make source-less RAGE reconstruction possible.

### Keep the Mac relatively clean

Use a devcontainer for documentation, Python tooling, parsers, result analysis, and portable C++ unit tests. **Build and profile the Metal executable on macOS**, using Xcode's macOS SDK and GPU tools on the host. Linux Docker images cannot substitute for the Apple frameworks and native signing/debugging/toolchain requirements.

### Day-one host checks (illustrative)

```bash
uname -m
sw_vers
xcode-select -p
xcrun --find clang
xcrun --sdk macosx --show-sdk-path
cmake --version
which gpucapture || true
which gpudebug || true
```

Record actual OS, Xcode, Wine/Highball, MoltenVK, Vulkan SDK, and RDR2 build versions in `docs/environment.md`. Do not alter the known-working game bottle during setup.

## 5. Repository structure

```text
rage-metal-lab/
├── README.md
├── CMakeLists.txt
├── CMakePresets.json
├── .gitignore
├── .devcontainer/
│   ├── devcontainer.json
│   └── Dockerfile
├── docs/
│   ├── charter.md
│   ├── environment.md
│   ├── legal-boundaries.md
│   ├── evidence-log.md
│   ├── capture-feasibility.md
│   ├── observations/
│   ├── architecture/
│   └── decisions/
├── src/
│   ├── app/                 # native macOS entry point/window
│   ├── platform/            # time, input, diagnostics
│   ├── renderer/            # renderer interfaces, passes, resources
│   │   └── metal/           # Metal backend
│   ├── scene/               # camera, transforms, LOD and culling
│   ├── assets/              # loaders for self-created/open test assets
│   └── tools/               # trace-metadata parsers, report writers
├── shaders/                 # original .metal shaders
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── scenes/
│   └── golden/              # synthetic golden images
├── scripts/
│   ├── verify_environment.sh
│   ├── run_benchmarks.sh
│   └── summarize_capture.py
├── benchmarks/
│   ├── definitions/
│   └── results/             # sanitized aggregates only
└── local-restricted/        # ignored: private reference traces/logs
```

`.gitignore` must exclude `local-restricted/`, game assets, executable dumps, `.gfxr`/`.gputrace` traces, credentials, and original game binaries. Use a separate private archival location for large captures; do not accidentally commit them.

## 6. Implementation phases

### Phase 0 — Charter, evidence rules and preservation

**Objective:** Ensure the scope is measurable, the current game remains playable, and claims distinguish fact from inference.

**Tasks**

- [ ] Create repository with initial charter, `.gitignore`, and research ethics / legal boundaries.
- [ ] Document hardware (M1 Max GPU/CPU/RAM), macOS, game store, game build, launcher, Wine/Highball version, renderer API, graphics settings, display resolution, and any relevant environment variables.
- [ ] Preserve the working game setup using an isolated copy/backup of its bottle configuration; do not copy or publish proprietary content.
- [ ] Define research observations as `Observed`, `Inferred`, `Hypothesis`, or `Unknown`, each with date, conditions and reproducible evidence.
- [ ] Choose reproducible offline gameplay scenarios; avoid online multiplayer, changing weather/time, and unpredictable combat for the first baseline.

**Deliverables:** `charter.md`, `environment.md`, `legal-boundaries.md`, baseline scenario checklist.  
**Exit gate:** The existing game still launches in the untouched configuration; setup is reproducible from notes.

### Phase 1 — Baseline and repeatable reference scenarios

**Objective:** Establish measurements before attaching instrumentation.

**Tasks**

- [ ] Verify in-game Vulkan API selection and whether the actual installed graphics bridge is MoltenVK.
- [ ] Select two scenes: **A:** stationary view (scene complexity); **B:** fixed camera sweep in a vegetation-heavy area (streaming/LOD).
- [ ] Keep resolution, display scaling, vsync state, graphics settings, save, camera path, and warm-up duration constant.
- [ ] Gather a short series of runs (suggested 5 per scenario), with per-frame CPU/GPU timing where available, median and p95 frame time, 1% low FPS if measurable, memory residency, and screenshots.
- [ ] Record cold versus warm loads separately and log visible pop-in; repeat runs without captures to quantify capture overhead later.
- [ ] Assign timestamps and hashes to baseline artifacts; omit screenshots from public Git if there are rights concerns.

**Deliverables:** `benchmarks/definitions/rdr2-baseline.md`, sanitized results CSV/JSON, screenshots stored locally, `docs/observations/baseline.md`.  
**Exit gate:** Two repeatable scenes and a stable baseline, with variability reported rather than hidden.

### Phase 2 — Prove observability on a controlled Vulkan application

**Objective:** Validate the tools without blaming RDR2 for problems in the capture setup.

**Tasks**

- [ ] Build a trivial Vulkan sample targeting the same class of graphics backend: rotating cube + one texture + indexed draw + uniform buffer.
- [ ] Enumerate available Vulkan instance layers and loader paths in the exact runtime under test.
- [ ] Install/configure GFXReconstruct for the sample, capture a small trace, inspect it with `gfxrecon-info`, and replay **on the same system/driver**.
- [ ] Record whether Vulkan calls travel through the Windows Vulkan loader, a Wine bridge, and/or macOS Vulkan loader. This determines whether a Windows or macOS layer can actually intercept them.
- [ ] Demonstrate an independent Metal GPU capture from the sample or from the native renderer scaffold.
- [ ] Document a decision tree for future captures: successful layer → attempt game capture; failed layer → stop and use noninvasive host GPU profiling / behavior-based comparisons.

**Critical caveat:** Setting `VK_LAYER_PATH` on macOS does not prove that a Windows game launched via Wine will load that layer. Layer architecture/bitness and the active Vulkan loader must match. Cross-platform GFXReconstruct replay is not guaranteed.

**Deliverables:** `capture-feasibility.md`, sample capture/replay log, validated command record, screenshot of sample replay.  
**Exit gate:** A known-good capture/replay workflow on the synthetic sample **or** a documented capture blocker with an alternative observation path. Do not spend unlimited time debugging injection.

### Phase 3 — Observe one short RDR2 rendering workload

**Objective:** Extract useful *structural* information from the game's graphics path.

**Tasks**

- [ ] Use only the isolated game configuration. Disable unrelated overlays/mods that might distort the graphics stream.
- [ ] If Phase 2 validated a compatible capture interface, attempt the smallest practical frame-range trace in scene A.
- [ ] If the game refuses to launch with the layer, stop that method. Investigate Metal GPU traces attached to the translating process if supported; otherwise rely on timing, screenshots, logs and public engine/API facts.
- [ ] Record counts and patterns where observable: command buffers, render/compute passes, draw calls, descriptor changes, texture/buffer allocations, synchronization, pipeline states and render targets.
- [ ] Identify one tractable phenomenon (recommended: visibility/culling or terrain draw batching) and document its behavior without claiming an exact implementation.
- [ ] Do **not** assume an RDR2 trace can be replayed on the native host or transformed into reusable game assets.

**Deliverables:** `docs/observations/frame-anatomy.md`, `docs/architecture/render-hypotheses.md`, private raw trace if obtained.  
**Exit gate:** A defensible behavioral specification with confidence levels, even if no proprietary trace can be replayed.

### Phase 4 — Native ARM64 Metal renderer skeleton

**Objective:** Establish a fully independent, reproducible macOS graphics application.

**Implementation order**

1. Build a native CMake/Xcode target for `arm64`, with an app/window, `CAMetalLayer`, input and clean shutdown.
2. Render a clear-color frame, then a triangle, then an indexed cube.
3. Add camera projection/view matrices, a deterministic clock, free-fly camera, depth testing, and resize handling.
4. Implement `IRenderDevice`, `Buffer`, `Texture`, `Pipeline`, and `CommandContext` abstractions without unnecessary generalization.
5. Add vertex/index buffers, a per-frame uniform ring buffer, basic texture loading for **owned test assets**, and pipeline-state caching.
6. Introduce debug labels and GPU capture points; enable Metal validation in debug builds.
7. Add error diagnostics (shader compilation, resource creation, frame presentation, GPU synchronization) and orderly GPU-resource lifetime handling.
8. Implement a repeatable headless/offscreen test path if practical, storing image hashes/metrics for synthetic scenes.

**Candidate interfaces**

```cpp
struct FrameContext { uint64_t frameIndex; double dtSeconds; };
struct CameraState { Mat4 view; Mat4 projection; Vec3 position; };
struct DrawItem { MeshHandle mesh; MaterialHandle material; Mat4 transform; };

class IRenderer {
public:
    virtual ~IRenderer() = default;
    virtual void resize(uint32_t width, uint32_t height) = 0;
    virtual void render(const FrameContext&, const CameraState&,
                        std::span<const DrawItem>) = 0;
};
```

Implement using C++20 and Metal-cpp with small Objective-C++ glue where needed. Use a conservative Metal feature subset proven on the actual M1 Max, not an assumed Metal 4 capability merely because the latest SDK exposes an API.

**Deliverables:** Native executable, CMake builds, basic automated tests, debug GPU capture, 100% original shaders/assets.  
**Exit gate:** App reports an ARM64 Mach-O binary, renders predictable frames, can be debugged/profiled, and exhibits no known resource-lifetime errors on clean exit.

### Phase 5 — Reproduce one observed technique on original assets

**Objective:** Turn the observation into a falsifiable implementation experiment.

**Recommended first technique:** Object visibility/LOD transitions, inspired by vegetation pop-in in the working game. It is independently testable and more tractable than the complete RAGE renderer.

**Tasks**

- [ ] Generate a synthetic terrain patch with 1,000–10,000 original proxy objects (trees/rocks as simple instanced meshes), including several LOD meshes.
- [ ] Implement CPU frustum culling as a baseline; record visible-set counts and time spent culling.
- [ ] Add distance-based LOD selection, hysteresis, and optional transition blending/dithering.
- [ ] Compare against a no-LOD and no-culling control implementation.
- [ ] Use deterministic scripted camera sweeps to reproduce pop-in conditions.
- [ ] Keep two fidelity dimensions separate: **behavioral** (which objects transition at what distance) and **visual** (how visible the transitions are). Similar appearance does not prove shared internal algorithms.
- [ ] Profile draw calls, triangle count, GPU frame time, CPU update time, memory and visible pop-in events.
- [ ] Connect each choice back to the documented observation, distinguishing testable evidence from design choices made for the new engine.

**Deliverables:** `src/scene/lod/`, controlled LOD scene, benchmark script, `docs/observations/lod-experiment.md`.  
**Exit gate:** Three controlled implementations (none/basic/hysteresis) produce reproducible measurements, visual examples and a written explanation of the observed trade-offs.

**Alternative first technique:** Terrain tiling and chunk visibility if Phase 3 finds stronger evidence there. Do not chase both simultaneously.

### Phase 6 — Evaluation, regression tests and reporting

**Objective:** Produce a credible research result rather than a one-off demo.

**Tasks**

- [ ] Test at fixed internal resolutions (e.g. 1280×720 and 1920×1080), with vsync/presentation controls reported.
- [ ] Warm each run; capture at least 5 comparable samples; report median and p95 CPU/GPU frame times and peak memory.
- [ ] Automate screenshots at predetermined camera frames and compare SSIM/perceptual error against the synthetic golden images, if useful.
- [ ] Run shader validation, resource lifetime tests, and soak tests (e.g. 20–30 minutes of repeated scripted flythroughs).
- [ ] Quantify instrumentation overhead and anomalous runs.
- [ ] Never compare the native prototype's FPS directly to RDR2 as evidence of a faster engine unless complexity, rendered output, resolution, scene content and workload are genuinely comparable.
- [ ] Publish only independent code and sanitized aggregated results.

**Deliverables:** `docs/reports/mvp-results.md`, plots and measurements, reproducibility checklist.  
**Exit gate:** Another person could build the native application from public project files and reproduce its synthetic benchmark within normal device/driver variance.

### Phase 7 — Optional selective static/dynamic binary analysis

**Objective:** Investigate specific unanswered hypotheses that graphics evidence alone cannot resolve. This stage is optional and may require legal review.

**Tasks**

- [ ] Select a narrow question (for example, whether visibility thresholds appear in host-side scene update logic).
- [ ] Inspect executable metadata, imported libraries and call-graph topology in Ghidra where lawful.
- [ ] Label candidate functions/structures and note why they are thought to relate to the target subsystem.
- [ ] Validate hypotheses with controlled reference-game observations; reject guesses that cannot be reproduced.
- [ ] Write neutral behavioral specifications; implement separate original code without copying recovered pseudocode.
- [ ] Do not attempt a full codebase reconstruction, loader patch, DRM bypass, or automated redistribution of decompiled code.

**Deliverables:** Restricted evidence notebook and public behavioral notes with proprietary material omitted.  
**Exit gate:** At least one previously uncertain, narrowly scoped question has improved confidence and has a documented verification method.

### Phase 8 — Longer-term decision

Choose **one** next direction based on findings:

- **A. Renderer research:** expand native material/shadow/deferred rendering techniques on original scenes.
- **B. World streaming research:** develop async scene streaming, culling, LOD and memory budgets on synthetic data.
- **C. Translation research:** study selected x86-64/ARM64 computational kernels in isolation, using self-authored examples; avoid equating a translated kernel with a complete native executable.
- **D. Stop:** retain the reproducible research result if game instrumentation is too constrained or would require prohibited circumvention.

A complete game reimplementation would require far more work: asset handling, animation, physics, sound, AI, scripting, networking, platform services and enormous content integration. It is not the implied next milestone.

## 7. Work breakdown / prioritized backlog

| ID | Task | Depends on | Priority | Done when |
|---|---|---|---|---|
| R01 | Repository, ethics, exclusion rules | — | P0 | Safe Git history and charter |
| R02 | Record environment + preserve game setup | R01 | P0 | Untouched game still runs |
| R03 | Two deterministic game baselines | R02 | P0 | Repeatable result set |
| R04 | Synthetic Vulkan sample and layer inventory | R02 | P0 | Loader topology documented |
| R05 | GFXReconstruct proof-of-concept | R04 | P0 | Synthetic trace/replay or blocker report |
| R06 | Metal capture proof-of-concept | R04 | P0 | Capture inspected on host |
| R07 | Observe game scene, brief trace attempt | R03,R05 | P1 | Frame anatomy/hypothesis report |
| R08 | Native macOS ARM64 window + triangle | R01 | P0 | Stable Metal app |
| R09 | Meshes, camera, buffers, depth, textures | R08 | P0 | Synthetic test scene |
| R10 | Frame timing + deterministic camera path | R09 | P0 | Benchmark JSON and repeatability |
| R11 | Instancing, culling and simple LOD | R07,R09 | P1 | 3 LOD variants render |
| R12 | Hysteresis / transition experiments | R11 | P1 | Reduced measured transition artifacts |
| R13 | Evaluation and report | R03,R10,R12 | P0 | Reproducible MVP report |
| R14 | Focused executable analysis | R07 | P2 | Validated narrow hypothesis |

**Parallel path:** R08–R10 can start while capture work is being investigated. Do not block native development on getting the proprietary game's frame replayed.

## 8. Definition of done for the MVP

- [ ] Existing RDR2 installation remains intact and launches normally.
- [ ] Research toolchain and environment inventory are documented and versioned.
- [ ] One synthetic Vulkan sample has been investigated for layer/capture feasibility.
- [ ] At least one reproducible RDR2 scene has baseline measurements and a documented rendering hypothesis.
- [ ] The independently created `arm64` macOS Metal application renders an original, deterministic terrain/vegetation scene.
- [ ] LOD/culling variants can be selected and compared in scripted runs.
- [ ] GPU traces for the **new** Metal app can be captured and inspected.
- [ ] Benchmark report includes methodology, raw aggregate results, variance, image examples, limitations and unanswered questions.
- [ ] Repository contains no proprietary game binaries, game assets, captured proprietary shaders or private logs.

## 9. Risks and mitigation

| Risk | Likelihood / impact | Response |
|---|---|---|
| Vulkan capture layer cannot attach to Wine pipeline | High / high | Validate on synthetic app; document loader seam; fallback to host GPU traces and behavior-based experiments |
| Capture works but cannot replay cross-driver | High / medium | Treat capture as analysis data; same-system replay only as optional proof; do not block Metal MVP |
| Trace is huge or contains proprietary resources | Medium / high | Record shortest possible interval; private local storage; never commit/export traces |
| Game launcher/DRM/anti-tamper rejects instrumentation | Medium / high | Stop intrusive attempts; do not bypass protections; continue with independent prototype |
| Metal API feature not available on M1 Max | Medium / medium | Query device/runtime capabilities and use supported fallback |
| Synthetic renderer is not actually RAGE-equivalent | Certain / high if overstated | Label it a technique experiment; define narrow, testable claims |
| Work expands into years-long engine reconstruction | High / high | Stage gates, narrow hypotheses, one technique per milestone |
| Changes disrupt working game environment | Medium / high | Isolated copy and read-only baseline; no modifications to production bottle |
| Unreliable performance comparison | High / medium | Same scene within prototype; separate original game baseline and contextual observation |

## 10. Indicative effort and go/no-go checkpoints

These are **rough solo-developer planning ranges**, not delivery commitments; capture tooling and platform problems may dominate the schedule.

| Stage | Rough effort | Key decision |
|---|---:|---|
| Phase 0–1: environment and game baselines | 1–3 days | Is the reference reproducible? |
| Phase 2: synthetic capture feasibility | 2–5 days | Is the toolchain usable? |
| Phase 3: first game observations | 2–10 days | Is there enough accessible evidence? |
| Phase 4: native Metal renderer foundation | 5–15 days | Can we build/profile real ARM64 rendering? |
| Phase 5: controlled LOD/streaming experiment | 5–15 days | Can we reproduce a chosen technique? |
| Phase 6: validation and written results | 2–5 days | Are findings reproducible? |
| Phase 7+: selective binary investigation | Open-ended | Is the extra complexity warranted? |

**Early-stop rule:** If game capture remains infeasible after a fixed exploration budget (for example, two working days after validating the synthetic sample), record the blocker and advance the independent renderer. The research output must not depend on an unsupported capture promise.

## 11. First implementation sprint — concrete sequence

The first sprint should have **observable results even if no RDR2 capture is possible**.

**Day 1**

1. Create `rage-metal-lab` with the exclusion rules and source layout above.
2. Run host diagnostics and record tool versions.
3. Document existing game's graphics path, settings and launch method **without modifying it**.
4. Record one baseline from a stationary scene and one from a camera pan.

**Day 2**

1. Build a trivial Vulkan sample using the actual loader/driver environment.
2. Verify the visible Vulkan layers and where API calls cross Windows/Wine/macOS boundaries.
3. Capture and inspect synthetic sample using GFXReconstruct, or write down the exact blocker.
4. Try GPU capture of a supported Metal application on the host.

**Day 3**

1. Create the native `arm64` CMake target and Metal-cpp integration.
2. Implement clear-color → triangle → indexed cube.
3. Record the first GPU capture of the **native** sample.
4. Add CI-style CMake build checks where available (macOS runner needed for Metal build).

**Day 4–5**

1. Implement camera controls, deterministic scene timeline and indexed mesh drawing.
2. Add an original small terrain tile and instanced placeholder trees.
3. Add frame-time logging and repeatable camera script.
4. Write a short research memo identifying the next rendering behavior to investigate.

**Sprint review acceptance:** a clean native ARM64 Metal demo, a known-good synthetic capture or documented blocker, and a reproducible baseline from the working game.

## 12. Important distinctions

- **GPU call capture ≠ recovered engine source.** It exposes API-level workload, not original scene management, AI, physics or all resource provenance.
- **Vulkan replay ≠ native Metal reimplementation.** Replay still uses a Vulkan implementation; the native renderer must be separately written.
- **Ghidra pseudocode ≠ original source code.** Types, names and control flow can be wrong or missing.
- **Running the game on Apple Silicon ≠ proving a native port will outperform Wine.** Replacing translation can help, but engine optimizations and equivalent workloads are essential to a fair claim.
- **Native ARM64 app ≠ native RDR2.** The MVP demonstrates research and selected independently implemented techniques only.

## 13. Reference documentation (checked 5 November 2026)

1. Rockstar — API selection and configuration: https://support.rockstargames.com/articles/2MQafAtBWiOUJrPDLx5I2U/err-gfx-init-error-when-launching-red-dead-redemption-2-on-pc
2. LunarG — GFXReconstruct Vulkan capture/replay guide: https://vulkan.lunarg.com/doc/view/latest/linux/capture_tools.html
3. LunarG — GFXReconstruct project and cross-platform caveats: https://github.com/LunarG/gfxreconstruct
4. Apple — Game Porting Toolkit 4: https://developer.apple.com/games/game-porting-toolkit/
5. Apple — Game Porting Toolkit repository, metal-cpp and samples: https://github.com/apple/game-porting-toolkit
6. Apple — Metal-cpp guide: https://developer.apple.com/metal/cpp/
7. Apple — Xcode command-line tool installation notes: https://developer.apple.com/documentation/xcode/installing-the-command-line-tools

---

**Recommended go/no-go framing:** Proceed with the small native Metal renderer regardless of whether the proprietary frame-capture experiment succeeds. Only consider a broader RAGE investigation after the research MVP has produced reproducible evidence and after the applicable legal constraints are confirmed.
