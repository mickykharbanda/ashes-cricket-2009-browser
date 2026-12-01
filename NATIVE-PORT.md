# Ashes 2009 native translation workspace

The playable browser version is a separate BoxedWine build in
`/Users/micky/Desktop/OYT/ashes-cricket-2009/boxedwine-port`.
Its measured gameplay speed was approximately 7 FPS. This workspace is the
unfinished alternative that translates x86 game instructions to C and builds
them for the host CPU using recomp-kit. A partial Chrome innings measured roughly
8–16 new FPS. A complete five-over Chrome match is now verified;
performance optimization is still unfinished.

## Current continuation, 29 November 2026

The original splash, title, theme setup (including the complete player model),
main menu and five-over England/Australia match setup are visually verified in
the native Metal-backed port. The original Antigua stadium and coin toss now
render, and the real game assigns the batting side after the toss. The first
ball setup with Australia 0/0 and England fielding is visually verified.
The native five-over match has now completed: Australia 79/1, England 73/0;
Australia won by six runs. Chrome now boots the translated engine through the
title, theme and main menu, and has now completed a real five-over Chrome match:
England 2/4 (5.0), Australia 3/0 (0.1), Australia won by ten wickets. Smooth
gameplay performance remains unfinished. The separate playable BoxedWine browser build is unchanged.

The real WebAssembly/WebGPU engine built successfully in
`build/web-aot-resume-build.log`. `start-browser.sh` now starts the automatic
local asset server at `http://localhost:8051/ashes2009/`; no folder selection
is needed. All 13 asset sizes and exact archive range bytes were checked in
`build/web-player-asset-verification.json`. Chrome renders the original
copyright screen (`output/playwright/aot-2026-11-28/startup.png`); that initial
build then overflowed its worker call stack. The general fix below now passes
both formerly failing startup loops in Chrome.

The diagnostic build (`build/web-aot-symbol-build.log`) emits
`build/web/recomp/Ashes2009Native.js.symbols`. Its WASM SHA matches the failing
engine, and the extended exception trace maps to repeated `body_0074e240` /
`fn_0074e2fd` calls (`build/web-callstack-mapped.txt`). The original listing
omits two arithmetic cleanup instructions before a listed loop edge; dispatch
through the recovered hole adds host stack frames each iteration. The emitter
now decodes and inlines only short arithmetic gaps with an already-live local
successor, keeping flags and standalone entry wrappers. It rejects control
transfers, partial instructions, padding and long gaps. The reproducer fails
before the fix; 450 translator/build/config tests pass afterward, including
80 randomized register/memory loop comparisons against Unicorn
(`build/web-inline-gap-final-regression.log`). `build/web-inline-gap-build.log`
is the arithmetic-gap rebuild. It gets past the first overflowing loop but
Chrome next overflows a tail cycle between `fn_0096ee70` and `fn_0096ee9c`
(`build/web-inline-gap-callstack-mapped.txt`). The general fix keeps normal
dispatch in tail position, preserving separate hook/watch/profile paths, and
enables Wasm tail transfers for all translated modules. A pinned Binaryen 133
post-link pass handles conditional tail positions the SDK's LLVM leaves as
ordinary calls. `kit/tools/recomp/finish_wasm.py` verifies the release checksum
and module function count, retains the established browser feature profile,
and writes a `.wasm.tail.json` stamp. The original SDK is unchanged.

The compiled, cross-translation-unit regression reproduces the legacy overflow
and passes a million transfers both with and without indirect hooks, plus
watch/profile checks, in Node (`build/web-tail-browser-compatible-fixture.log`)
and stock Chrome 158 (`build/web-tail-real-chrome.log`). This is compiler/runtime
evidence, not a game match. The finalized game engine is verified against its
served SHA in `build/web-proper-tail-served-engine.json`. Stock Chrome 158 with
fresh origin storage (usage zero before Start) automatically imports and boots
the original title, theme and main menu. Screens are retained under
`output/playwright/aot-2026-11-28/proper-tail-*.png`. The title reaches roughly
120 new FPS, but the 3D theme/menu drops to about 9 FPS; this is not evidence of
match performance. A main-thread CPU profile and a temporary, restored WebGPU
upload counter identify repeated 2 MiB buffer writes: 6,096,001,984 bytes in a
four-second menu probe (`~/.cache/ashes-browser/browser-upload-probe.log`).

Direct3D 9 buffer Lock previously ignored its size argument, staged the entire
buffer and dirtied the whole GPU mirror on each Unlock. The shim now validates
the range and stages/copies/uploads only its union across outstanding locks.
WebGPU rounds partial index-buffer writes to four-byte boundaries using its
shadow copy to preserve adjacent bytes. The native DirectX suite passes 142,834
checks including vertex/index range, nesting, canary and overflow regressions
(`build/cmake/macos/Testing/Temporary/LastTest.log`; video disabled for this run).
The live four-second upload probe fell from 6,096,001,984 bytes to 17,608,064
bytes (99.71% reduction), recorded in
`build/web-buffer-range-upload-comparison.json`. Chrome reached a real human-side
England innings at 5/3 after 2.3 overs, with roughly 10–17 new gameplay FPS, then
stopped producing frames. That run is not a completed match.

Worker samples identified two import-free completion-counter loops. Making every
existing checkpoint force a scheduler handoff regressed browser startup. That
broad change has been reverted. The replacement keeps ordinary checkpoints on
the original time slice and adds an explicit polling API only on three configured,
taken conditional backedges. Translator tests compare JNZ and LOOP execution,
including untaken exits, with Unicorn; 458 focused tests pass. All 72 native
platform-contract checks pass, including bounded worker progress, atomic sections
and guest CPU preservation. `build/web-taken-poll-build-retry.log` records the rebuild
in progress. All 36,137 main-game and 21,399 auxiliary assembly listings have
been read successfully from local pins; selected switch-check C listings and
generated sources are pinned too. The finalized engine SHA is
`6998f431ea73e5b15fa905b73f54038739e1a931b6161d38db442ce396fbf85d`;
`build/web-taken-poll-served-engine.json` verifies its actual HTTP bytes. Fresh
Chrome 158 with zero origin storage reached the title, ODI setup, Antigua and
coin toss. The copyright screen's long cold-load pause cleared; it was not a
permanent stall. Menus sampled roughly 30–36 new FPS. The human-side England
run then terminated during the player introduction: TrackMouseEvent had unknown
stdcall argument count, followed by a call to 000003c0 and process exit
0xc0000409. `build/web-taken-poll-termination.json` retains the full log. This
is a failed match test, not a successful match.

The new TrackMouseEvent shim registers one stdcall argument and models client
hover/leave tracking, query, cancellation and destruction cleanup. It reports
non-client tracking unsupported because the host models no non-client area.
All 90 focused platform checks pass, including notification delivery and stack
preservation (`build/mouse-tracking-platform-proof.log`). The driver now stops
on guest access violations or process exit; the player displays termination
rather than silently retaining a frozen frame. `build/web-mouse-tracking-build.log`
records the completed rebuild. Its finalized SHA is
`c508e1c105678ea7705ab12f5f43c8c72e0a9079753966b09db59102f68c9634`
(375,209 functions), checked against actual HTTP bytes in
`build/web-mouse-tracking-served-engine.json`. The player exit-message fixture
passes in Chrome (`build/web-exit-status-chrome-proof.log`). The real-game Chrome run completed: England 2/4 (5.0), Australia 3/0 (0.1),
Australia won by ten wickets. The game was controlled through ordinary Chrome
keyboard events with human England selected; scores and clocks were not edited.
The 316 retained input records span 680.5 seconds. Both the winner and the fully
revealed final score were independently inspected. Evidence is linked at
`output/playwright/2026-11-29-mouse-tracking-match/verified-final-score.jpg`,
`verified-match-result.json`, and `build/web-completed-match.json`. The exact
completed engine is copied outside iCloud at
`~/.cache/ashes-browser/completed-match-engine-c508e1c1/`. Gameplay remains roughly
8–16 new FPS; a full match proves completion, not smooth performance.

The next experiment is optional standard WebAssembly SIMD (`--web-simd`,
`RECOMP_WEB_SIMD`). The baseline lacks `-msimd128`. It enables LLVM vectorization
without changing guest arithmetic rules or using relaxed floating-point math.
The compiler fixture now also checks 10,000 four-lane arithmetic cases against
exact integer references. The baseline and SIMD fixtures both pass in Node,
and the SIMD fixture passes in Chrome 158 with a million plain transfers,
a million hooked transfers, frame watching and profiling. Disassembly confirms
packed f32x4 multiply/add instructions. The 463 focused translator/build/config
tests pass. Proof is in `build/web-simd-math-chrome-proof.log`,
`build/web-simd-math-instruction-proof.json` and `build/web-simd-tail-node-proof.log`.
`build/web-simd-game-build.log` is the full-game rebuild in progress; actual SIMD
gameplay speed remains unverified. The scalar match's 17 readable gameplay HUD
samples have median 13.5 new FPS, range 11.5–16.5. These are sampled readings,
not a timed benchmark (`build/web-scalar-gameplay-fps-samples.json`).

iCloud repeatedly offloaded source files, Python caches and generated build
metadata while the build was active. Sources were recovered by exact Git/patch
blob hashes; offloaded placeholders were preserved for regeneration. Local source
hardlinks and a cached Python environment/dependency sources avoid those reads.
`start-browser.sh` prefers the cached build environment when present, keeps
Python caches and the served player outside Desktop, and supports ASHES_PYTHON,
ASHES_PLAYER_DIR and ASHES_PORT overrides. Asset staging reports are replaced
atomically, avoiding downloads of old offloaded reports. No files were deleted
to free disk space. The earlier copy failure occurred during disk pressure;
the completed engine itself was retained.

Chrome initially reported an OPFS truncate failure during import metadata writes.
Import writes now close handles on failure and check short writes; retry imported
the EXE and streamed the original archive/DLLs successfully. Fresh origin storage
(usage zero before Start) also booted the completed Chrome match. The actual import worker now passes fresh
and cached imports in a dedicated Chrome test folder, recorded in
`build/web-import-real-chrome.log` using `tools/probe_browser_import.js`.
`tools/drive_browser_match.py` uses the
isolated Playwright CLI session `ashes-aot` with ordinary timed keys and retained
PNG/JPEG and OCR evidence, an owned Mac wake assertion and a frozen-frame watchdog.
It completed the five-over Chrome match retained above.

Geometry instancing was missing. `IDirect3DDevice9::SetStreamSourceFreq` was a
stub, so the game's instanced draws lost their per-instance stream: it was read
as vertex data and each instanced mesh collapsed. In a Brisbane night match the
stands carried flat black quads and thin black spikes, and distant figures drew
as coloured slabs, while close characters, which are not drawn this way, were
correct. The shim now stores the per-stream setting, rejects a zero count or
divider, both flags together and an out-of-range stream, and carries the
instance count and the per-instance step through `HostD9Draw`. WebGPU, Metal and
Vulkan each step a per-instance stream per instance and repeat the draw; the
vertex-layout cache key separates the two step modes. Direct3D 9 instances
indexed draws only, so every other path still draws once. 142,896 DirectX checks
pass, including a new `D3D9 stream source freq` test. The rebuilt web engine was
replayed on the same 20-over England/Australia night match at Brisbane: the
stands, the toss and the first over render without the stray shapes. The seats
remain empty, which is not the same defect and is not yet explained, and
gameplay still measured roughly 9-15 new FPS, so this is a rendering-correctness
result, not a performance or crowd-population one.

The frame rate was then measured rather than guessed. The GPU was never the
limit: a Brisbane night match drew 450-670 draws a frame while the backend
reported 1.1 ms of GPU work, and the browser's main thread, which owns the
WebGPU device and drains the render queue, was idle 95% of the time with a
hand-over latency of 0.01 ms. The cost was all on the thread running the game.
`RECOMP_IMPORT_PROFILE` was added to say where that thread's frame goes: it
times every crossing from translated code into the runtime, per thread, and
every 120 presents prints the wall clock split into the game's own code, the
crossings and time parked in a blocking shim, with the costliest imports named.
It is off unless the variable is set, because it reads the clock twice per call.

It found 36,089 crossings a frame, about 88 for every draw, and named
`ntdll.dll!__wine_dbg_header` as the single most expensive import in the game -
ahead of every Direct3D call together - at 24.2 ms a frame for a shim that
returns -1 and nothing else. The callers are inside the substituted Wine
msvcrt (image base 0x10000000), which traces nearly every C-runtime call it
serves. Three changes followed. The dispatch wrapper no longer copies the
import's name, validates the exception chain or logs on every call; all of that
is now taken only when a diagnostic is switched on, and the rare paths that need
the name fetch it lazily. A shim that answers with a constant is marked trivial
and skips the scheduling checkpoint before it, which cannot matter for a call
that neither blocks nor yields and which read the clock. And `__wine_dbg_header`
now clears the trace and warn bits of the channel it is passed, which is what
WINEDEBUG=-all does; because each trace site tests that byte inline, the guest
stops calling in at all. Errors and fixmes are left enabled.

Measured on the same scene, with the profiler on throughout: 108.8 ms a frame
became 62.8 ms, crossings fell from 36,089 to 11,737 a frame, and the game's own
code fell from 52.6 ms to 35.7 ms - the guest had been building trace arguments
it then discarded. With the profiler off, a 526-draw stadium frame went from
11.6 to 18.0 new FPS, and 671-draw gameplay from about 10 to 11.1; per draw the
frame cost fell from roughly 0.16 ms to 0.11 ms. 142,896 DirectX checks pass.

This does not make the game smooth. After the change the same frame is still
about half the game's own translated code, which runs several times slower than
the original x86 would; no work in the graphics layer reaches that. Treat 11-18
FPS as the measured state, not a playable one.

## On-screen controls

The browser player assumes a keyboard and a mouse, so a phone has nothing to
drive it with. `web/player/touch-controls.js` draws a pad over the game and
turns touches into the events the guest already understands; nothing in the
engine changes. It follows the layout Cricket 07's browser controls established
(cricket07-public/site/play/touch.js), which mirrors that game's Android pad, so
the two feel the same in the hand: a left thumbstick holding the arrow keys with
a dead zone, an action diamond under the right thumb, menu keys along the top,
drag-to-move and size/opacity settings kept per browser. Which buttons appear is
read from the game's own `inputHints.bindings` in games.json rather than written
here, so another game needs no code; a binding the pad does not understand is
left out rather than guessed at.

Two things it does that Cricket 07's does not. Ashes drives its primary action
and its aiming with the mouse, not keys, so a touch landing on no control is the
pointer: it moves there, and clicks on release only if the finger stayed put, so
dragging to aim does not also play a shot. And a tap is shorter than a frame -
the guest samples input once a frame, and a press and release inside one frame
is never seen - so a key is held for a minimum time however briefly it was
touched, with a second press inside that window cancelling the pending release
instead of restarting the key. That minimum is 260 ms, measured rather than
chosen: 120 ms was still dropped at the title screen, because a frame here runs
60-200 ms. A stick push still steps exactly one menu row.

Fullscreen is wired the way Cricket 07 does it: the stage goes fullscreen so the
pad goes with it, the button is always pressable (a control that fades out
entirely cannot be pressed at the moment it is reached for), Alt+Enter toggles it
on a keyboard and is swallowed so Enter does not also reach a menu, a touchscreen
enters on first touch and asks for a landscape lock, and Escape is held back from
the browser through the Keyboard Lock API where it exists so a tap of it reaches
the game. The embedding page grants the frame `allow="fullscreen"` and
`allowfullscreen`.

Verified in Chrome at `?touch=1`: the pad's buttons and thumbstick drive the
title screen and the menus, a tap steps one row, and the pad no longer swallows
presses meant for the page's own controls. The fullscreen transition itself is
NOT verified - this browser refuses `requestFullscreen` from automation at the
top level too ("not granted"), so the failure is the environment and not the
code, and the path above has only been read, not seen working. It needs a real
tap on a real phone before it can be called done.

## Where the rest of the frame goes

A sampling profile of a native match (`sample`, 15 s, 6,176 samples on the
thread running the game) found the cost is not spread across the translation at
all. Half of that thread - 2,990 samples - sits in one seven-instruction guest
function, `FUN_00760ed0`: it writes 1 to a byte, then reads that byte back and
loops while it is non-zero. A spin-wait. The thread it waits for,
`body_00760f80` in the next function along, spends 5,503 of its own 6,176
samples inside `Sleep`, parked by this runtime's scheduler on a condition
variable. The pair is a job queue: the main thread posts work and spins, and the
worker polls for it with a short sleep.

That matters here more than it did on the original machine. Guest threads take
turns holding a baton, so only one runs at a time; the spin and the worker's
sleep cannot overlap the way two cores overlapped them. Every handoff costs a
whole sleep period of dead frame time, and because the spinning is translated
guest code it is counted as the game's own work, which is what earlier made the
frame look like a translation-speed problem.

`RECOMP_SHORT_SLEEP_YIELD=<ms>` treats a sleep of at most that many
milliseconds as a yield, handing the baton straight over. Measured natively on
the same scripted match, heavy scenes went from 42.1 and 44.3 FPS at 325/327
draws to 48.1 and 50.5 FPS at 340/333 - about 14% faster on slightly more work,
or 0.071 to 0.060 ms per draw. Two samples per case, consistently separated. It
is OFF by default: it moves guest timing, and this runtime's own notes record a
game whose intermittent race changed odds when timing moved. The runtime test
suite cannot vet it either - `runtime_tests` hangs in this tree before any of
this session's changes, in `test_loader`'s `run_entry`, where the stub test host
cannot advance past a call the generated table does not carry.

The same baseline shows a second, separate gap. Native runs this translation at
42 FPS with 327 draws (0.071 ms/draw) while the browser manages 18 FPS with 526
(0.106 ms/draw) - about 50% more expensive for the same work, with the GPU idle
in both. That is the browser's execution of the wasm, not the quality of the
translation, and it has not been investigated.

Reaching 30 FPS in the browser needs the 55 ms stadium frame down to 33 ms, a
1.67x gain. A 14% scheduler win does not get there on its own.

Because the test suite cannot vet that switch, it was put through a full
scripted match instead (`build/native-full-match.script`, 6,463 steps, 71
captured frames) with and without it. Both runs completed every capture with no
faults and no undeliverable calls, and both ended at the same stage of the
second innings - the control at AUS 25/0 after 1.4 overs, the switched run at
AUS 29/1 after 1.5. The different scores are the game's own ball-by-ball
variance, not a discrepancy; the switched run being slightly further through the
same scripted time is what a faster run looks like. One clean match cannot rule
out a race, but it is the evidence available without the suite.

The native gain did NOT reproduce in the browser. Re-baselined in Chrome on the
same build and the same scripted path: without the switch, 21.4 FPS at 511
draws and 21.0 at 554 (0.091 and 0.086 ms per draw); with it, 22.4 at 481, 19.1
at 578 and 17.0 at 558 (0.093, 0.091, 0.105). Per draw the two are the same
within the spread, and the spread between scene moments - textures climbing
from 258 to 340 as the match loads in - is as large as any effect. So this is a
native-only win so far, and there is no case for turning it on for the web
build. Why it does not carry over is unexplained: the browser's own 50% per-draw
penalty may simply dominate it.

(That re-baseline also supersedes the 18 FPS figure recorded above for the
stadium scene, which was measured while builds were running on the same
machine. The browser currently sits at roughly 21 FPS there.)

## The game makes no sound

NOTE (2026-12-01, later): a change by the Codex session in kit/dx/dsound.cpp
addresses exactly this. `DirectSoundEnumerateA` now advertises the host mixer's
concrete playback device alongside the NULL-GUID primary alias, on the grounds
that an audio library may skip the alias to avoid listing the default device
twice - which would leave FMOD with no usable device, and is consistent with
everything measured below. Re-measurement with the harness below is in progress
and this section has NOT yet been updated with the result.


Measured, not inferred. A scripted native run through boot, the menus, the toss
and into a match, with the audio engine started (it is only disabled by
RECOMP_HOST_NO_AUDIO, which was not set), ends with the host's own summary:

    audio:              0 plays, loudest sample 0.000
    audio channels in use: 0 of 0 allocated

Loudest sample 0.000 is literal silence: the mixer was asked for nothing and
produced nothing. The QMixer counters agree - 0 waves opened, 0 plays asked, 0
channels opened, volume never set - and RECOMP_AUDIO_DUMP wrote no file, so no
DirectSound streaming buffer was ever filled either. The browser build matches:
tracing the first 300 audio events through startup and the title screen yields
none. Only two audio-adjacent imports are unimplemented in the whole run
(`WINMM!waveInGetNumDevs`, which is recording, and nothing for output), so
nothing is failing for want of a shim; the game simply never asks to play
anything.

This is consistent with what this document already said - the FMOD work
"establishes translation coverage, not correct execution or audio", and the
FMOD probe "is not a game or audio test" - but it had not been measured before.
The game uses FMOD Ex, and why FMOD opens no output is not yet known. It is a
separate piece of work from the frame rate.

Separately, MIDI music is silent by design here: "no SoundFont was found, so the
music is accepted and not heard".

## Short key presses are dropped

Reproduced in Chrome: on the title screen, a real Enter press through the
browser left "PRESS ENTER" on screen, and a real ArrowDown on the main menu did
not move the selection - while the same keys dispatched with a hold of 30 ms or
more worked every time. A keydown and keyup sent back to back with no gap at
all is lost.

The cause is in this file's own first paragraph: "The game reads input twice
over: DirectInput for the keyboard array and the Win32 message queue plus
GetAsyncKeyState". Both are polled state, not an event queue, so a key that
goes down and comes back up between two of the guest's polls never existed as
far as the game is concerned. The host currently mirrors the real key state
exactly, so it passes that gap straight through.

This matters most exactly when the game is slowest. At the title screen, 120 FPS
means an 8 ms window and nearly any press survives; in a match at 10-20 FPS the
window is 50-100 ms, which an ordinary quick tap can fall inside. So the symptom
is input that works in the menus and goes intermittently dead during play.

Fixed in the host, where both readers are fed from one place
(host/input.cpp, set_key). A release is now held back until the guest has
actually looked: until it reads the input state once more, or 260 ms passes,
whichever comes first. The read is the real condition, so a tap is down for
exactly one of the guest's polls and cannot walk two menu rows; the timeout is
only a backstop so a key can never stick down if the guest stops reading. It
sits below both DirectInput and GetAsyncKeyState, so it fixes the real keyboard
and the on-screen pad together rather than each separately.

Verified in Chrome on the rebuilt engine, against the two presses that did
nothing before: a real Enter on the title screen now advances to Choose Your
Theme, and a real Right cycles the theme from England to Bangladesh. (A real
Down on that screen still does nothing, which is correct - the screen's own
prompt says the arrows that cycle it are left and right.) 142,917 DirectX
checks pass.

## Earlier native bring-up checkpoints

These notes retain earlier investigation states; the verified browser result and
current performance gap are recorded above.

The clean interpreter run is `build/native-boot/boot-pla_qn16`.
Its retained `smoke_live_840607770000_0011_confirm_present.png` visually shows
Australia 7/0 after 1.0 overs. The run continued through both five-over innings.
`observed-match-result.png` and `.json` retain the independently inspected
summary. The direction capture at cycle 0541 shows the winner; its subsequent
confirm capture shows England 73/0 while the summary fades. No unknown targets
or unmodelled instructions appear in the log. Result detection initially
missed the game's wording `won the match by`; the matcher now recognizes it.
Checked against all retained journal entries, it matches the one actual result
and rejects every other captured screen. Live inputs are ordinary keyboard events;
guest scores and game bytes are not changed. The FIFO capture reader now waits
for readiness with `select` instead of sleeping after each small pipe buffer.
Stopping the earlier reader mid-capture caused SIGPIPE in `boot-jm_gahc7`;
that was a harness interruption, not successful shutdown or a game crash fix.
After the completed match, the host's scripted quit still stalled. The owned
smoke process was terminated to release resources for browser compilation;
`result.json` therefore records -15. This does not establish clean native exit.

The first real WebAssembly build is in progress. `build/web-aot-first-build.log`
records an ENOSPC failure while compiling generated source; available storage
subsequently recovered without deleting files. The incremental retry uses two
jobs and logs to `build/web-aot-retry-build.log`. After storage recovered, the
incremental build resumed with four jobs in `build/web-aot-resume-build.log`.
It is not a verified browser
boot. `start-browser.sh` stages the pinned inputs and serves the translated
player with automatic game-file hosting; only its shell syntax/help have been
checked so far. The browser build and real Chrome test are still required.

The native app now configures its final plist version before signing, retaining
unchanged plist bytes. `build/native-plist-app-build.log` built and signed
`/Users/micky/.cache/ashes-native/Ashes2009Native.app`; an independent strict
signature verification still passes after the interpreter test reconfigured
CMake (`build/native-plist-reconfigure-test.log`, one CTest target passed).

`build/native-next-entries-build.log` completed successfully. The original
EXE now passes the added parser callback and stack dispatcher roots, with
its original continuation preserved. `boot-swatm4ts` reached the title screen;
`build/native-boot/boot-swatm4ts/frames/smoke_boot_030_present.png` is the
verified title capture. Periodic Direct3D readbacks replaced reliance on CPU
pixel counters, which incorrectly suggested GPU frames were black.

Standalone DirectShow FilterGraph creation fixes intro-video cleanup. Empty
graphs own playback state and expose safe MediaControl/MediaEvent stop and
release. AddFilter/RenderFile remain E_NOTIMPL, so movie playback is unverified.
The game's normal fallback gets through startup.

DirectInput now enumerates its keyboard slots and mouse axes/buttons, including
callback filtering and stop. The original game then accepts scripted Enter:
`boot-ptqr22lo` progresses into profile setup and reaches the missing
SHCreateDirectoryExA call. That API now creates real missing parent directories
through the writable guest resolver and reports existing-path/error results.
`build/native-shelldir-boot-summary.log` confirms profile setup gets further.
The next failure is a null call at D3DX effect evaluator return 17059ac9.
A watchpoint (`boot-uogjtfp2`) proves 4bdb9574 first holds compare opcode
0x15, then recovered routine 17061fc0 clears it. Its scalar MOVSD XMM1,[EAX]
was incorrectly recovered without operands and emitted as string movsd(c),
which writes through EDI. Recovery now retains XMM operands for ambiguous
MOVSD/CMPSD mnemonics; true string forms remain implicit. The regression
checks recovered load/store operands and generated scalar operations.
All 419 focused checks pass. `build/native-movsd-recovery-build.log` links;
`boot-2ctplatm` passes the effect evaluator and renders Choose Your Theme.
`frames/smoke_after_enter_present.png` was visually inspected. No null-call
bypass or alteration of original game code has been added.

Boolean shader setters/getters now retain stage-specific device state.
GPU draw preparation specializes only external boolean registers actually
read, caches variants by program and bit pattern, and respects in-shader
defb definitions. Original shader bytes remain unchanged. This uses the
existing common shader generators for Metal/Vulkan/WebGPU. `boot-q9jvb6cc` visually verifies the restored player shirt and subsequent
main menu (`smoke_theme_present.png`, `smoke_settled_present.png`). Cache growth
and specialization cost still need gameplay performance measurement.

WaitForSingleObjectEx now uses the real scheduler with three-argument stack
cleanup. `boot-oxfd_cai` has no unknown targets or unsupported instructions;
its shutdown still ends at the watchdog. No clean exit claim is made.

Other compatibility work includes large heap allocations, eight DLL
initializers, archive polling yields, BSTR/command-line ownership, DirectSound
8, real D3D9 swap-chain/shader objects, concrete-compatible resource queries,
packed SSE2 arithmetic, virtual geography and resumable guest stacks.
787 of 800 encoded dispatcher handlers translate; thirteen reach INT3 and
remain unsupported. Original code bytes and assets are unchanged.

Verification: 419 focused translator/build/configuration checks passed.
The latest runtime suite passes 66 native platform checks. Graphics/audio
passes 142,712 checks with zero failures. Source-boundary and diff-whitespace
checks pass. The wider runtime suite previously had unrelated failures;
these focused results do not establish a fully passing runtime or gameplay.

`boot-uensp7d2` visually verifies ODI creation with a five-over exhibition.
`boot-t5xf5sp9` navigates teams and ground selection to Match Details for
England versus Australia at Antigua & Barbuda. Starting the match reaches
an undispatched original stack stub 01740560 from 0044ae48. That stub and
0044ae4e continuation are now declared, together with menu destructor
0040aaf3 and its 004310a6 RET. The stub pushes its original metadata, adjusts
the dispatcher address under PUSHFD/POPFD, then returns to 00caf6a0; no
instruction replacement or null-call bypass is used. The rebuild linked successfully in
`build/native-start-match-build.log`. The resumed stadium-loading test is
`build/native-start-match-summary.log`; stadium output is still unverified.

`boot-y5_0u5_k` confirms the prior start-match stub and destructor now execute;
loading next reaches 01740380 from 0043e3b1. To avoid one rebuild per wrapper,
`tools/prepare_indirect_roots.py` checks original Ghidra JMP records against
pinned EXE instruction bytes and pointer values. It recognizes two exact
stack-wrapper forms that transfer to the same dispatcher: direct CALL or
flag-preserving adjusted RET. The 46 wrappers in the cluster already reached
by native execution are enabled. Their actual continuation addresses are
derived from original relative return branches in .text, rather than assuming
a six-byte offset. These combine with the 800 handler roots in
`native-inputs/native-roots.txt`. Inline metadata is never explicitly seeded.
Six game-specific audit regression tests pass.

The full-map recognizer also found 145 wrappers in other clusters. A first
broader build failed strict literal-target validation at six continuation
paths, so those other clusters are not enabled or claimed as covered. The
focused rebuild `build/native-wrapper-cluster-build.log` links successfully,
and all 46 wrapper entry points appear in the generated table. These are execution candidates, not complete gameplay
coverage. Original game bytes remain unchanged.

`boot-hp91cm82` passes that wrapper cluster but reaches a small continuation
at 00403ce6 that saves flags before loading a value and tail-jumping to the
original continuation. The fallback interpreter now supports PUSHFD/POPFD,
settling pending flags on save and discarding superseded flags on restore.
Four native regression checks cover branching, DF/IF, arithmetic flags and
stack balance. `boot-1dvtzzz_` then reports no unknown targets or unsupported
instructions; it reaches D3DX conversion and aborts on a Metal BC2 compressed
texture being used as a render target.

StretchRect now returns INVALIDCALL for unsupported DXT GPU conversion so
the real D3DX software path can run. Surface GetContainer honors the requested
IID, and 2D/cube texture QI no longer allows an incompatible interface.
142,712 graphics/audio checks pass, including compressed-block preservation
and proper interface rejection. The next boot is
`build/native-dxt-stretch-summary.log`; visible stadium output is pending.

`boot-f9_inf97` passes the compressed-format conversion without the Metal
abort, then reaches continuation 00407624, whose CMP tail-jumps to 0043c34a.
The prior candidate 0043c349 is a leftover byte of the displaced instruction;
this proves a fixed six-byte continuation offset is insufficient. The audit
now finds 49 original relative payload exits covering all 46 wrappers, with
47 distinct continuation addresses (offsets six through nine). Combined
wrapper/continuation/handler roots total 893. It independently reproduces the
observed 0040762b -> 0043c34a exit. This preserves original instruction lengths
and lets the small integer interpreter hand off to the correct AOT entry.
Rebuild `build/native-real-continuations-build.log` linked successfully.
All 93 wrapper/actual-continuation entry points are present in the generated
table. `boot-07sl6opo` passes those continuations with no unknown targets or
unmodelled instructions, then faults at 0045f689 during match loading. The
bounded stack/object dump in `boot-wcp709xx` shows 004616b0 returning the end
of a two-entry side-role vector: neither role matched the requested zero value.
The Lua caller asks for an incoming batsman and falls back to the on-strike
lookup. Initialization and original-game role assignments are under investigation;
the invalid lookup is not skipped or replaced.

`boot-xnruqg31` confirms both role objects retain their constructor value 2;
no side-assignment setter runs before the failed lookup. The profiling caller
stack in `boot-t3ykqsc1` locates the access inside a cutscene invoked from the
normal game script update. `boot-qklgwn0c` records Lua requesting cutscene ID
zero immediately after the initial ID 78 cutscene. Original compiled Lua was
read from archive member e8331f79; its incoming-batsman script explains the
invalid early access. `tools/inspect_embedded_lua.py` parses all 423 embedded
Lua 5.1 chunks without changing them, retaining matching listings under build/.

The original Lua integer getter 0076f790 uses CVTTSS2SI on its four-byte float
plus type tag. The translator wrongly treated that mnemonic as double precision
because it does not end in SS, generating rdf64 instead of rdf32. Its memory
and XMM forms both reproduce an incorrect zero against Unicorn in
`build/native-cvttss-before.log`. The fix selects the single-precision source
explicitly and handles masked invalid single/double conversions without an
undefined host cast. All 22 focused conversion cases pass, including poisoned
adjacent data, negative fractions, NaN, infinities and integer limits.
The original-game rebuild is `build/native-cvtt-recovery-build.log`; actual
match-loading progress is verified in `boot-tyyfiith`: the original stadium,
players, umpire and coin toss render. The trace shows correct nonzero cutscene
IDs, then real side initialization assigns batsman roles 0 and 1. The run exits
at the subsequent start-of-innings transition, not at the former role lookup.
Its new missing targets are commentary predicate 0068ffa0 and original byte
store payload 00408996 (tail-jump 0043ca80). No full match or FPS gain is claimed.

The callback address comes from a MOV-immediate initializer at 00694170, not
an aligned data-table pointer. The root audit now validates all 92 original
callback assignments byte-for-byte as C7 81 instructions followed by RET and
checks that every target is original .text. Combined handler/wrapper/callback
roots total 985; the observed byte-store payload is explicitly declared in
game.toml. Eleven audit regressions pass. The next build and run are recorded
under `build/native-innings-roots-*`. The rebuild linked successfully, and
`build/native-innings-root-coverage.json` verifies all 92 callbacks plus the
observed payload have generated dispatch entries. The live original-game run
is `boot-vh8fo63e`; its input driver logs to `build/native-live-match-driver.log`.
That run passes both prior missing targets and reaches the first-ball camera
and scoreboard (`smoke_live_910702642000_0008_direction_present.png`). Normal
bowling input then invokes missing virtual method 0046c2b0 at return 00463c1f;
its unconsumed float argument causes the subsequent return-address cascade.

`tools/prepare_vtable_roots.py` validates original x86 MSVC complete-object
locators, class/struct type names, class hierarchies and matching first-base
type descriptors before accepting virtual methods. It identifies 1,824 RTTI
tables with 5,392 distinct .text method addresses, including the observed
`aiActionBatsmanBackUp` table 00a2ee04 and method 0046c2b0. These are original
metadata-backed entries, not speculative opcode guesses or replacements.
The merged native root list now contains 6,377 addresses. Twenty-five root
audit tests pass. Strict translation passes and native compilation is running in
`build/native-vtable-roots-build.log`. Coverage in
`build/native-vtable-root-coverage.json` finds 5,391 method entries, including
0046c2b0. The sole remaining metadata pointer, 0074656e on
`crSingleton<ngSystem>`, points to INT3 bytes in the original static image and
is not replaced with a return or advertised as translated. First-ball
execution in `boot-e39pyb32` now plays deliveries and scores real runs: the
retained `smoke_live_369549047000_0034_direction_present.png` shows England
6/0 after 0.3 overs. That run still has one unhandled byte predicate, 00467600,
so it is partial compatibility evidence, not a passing full-match test.

The predicate performs a null check, XOR AL,AL and MOV AL,[EAX+0x28]. The
small-code interpreter now supports byte MOV, ADD/SUB/CMP/AND/OR/XOR, TEST and
SETcc, with correct AL..BH encoding and byte-wide flags. It preserves pending
32-bit flags across byte MOV/SETcc. All 51 native interpreter checks and 600
Unicorn comparison routines (including mixed byte/dword instructions) pass in
`build/native-byte-interp-*`. The updated runtime links successfully without
another full game translation. The fresh live run is `boot-jm_gahc7`, driven
by `build/native-byte-match-driver.log`; its result remains pending.

Browser preparation has a private `original/web-game` staging root with 13
original files, avoiding the native input root's external symlinks. Staged
files use hardlinks where possible; original bytes are unchanged. The hosted
manifest includes the real 2,104,436,288-byte archive. A temporary local server
passed archive HEAD sizing and an exact 32-byte HTTP range response. This is
asset-serving verification, not a browser game boot. The local Emscripten
5.0.7 SDK exposes the FetchFS bridge symbols the bounded backend uses; actual
web compilation remains pending.

The visible native app compiles, but the Desktop File Provider immediately
reattaches FinderInfo to its .app root, making codesign verification fail.
Signing a temporary non-synced copy succeeds; copying it back invalidates it.
The macOS packager now permits a separate `RECOMP_MAC_BUNDLE_DIR` CMake cache
path, preserving the default for other workspaces. This checkout uses
`/Users/micky/.cache/ashes-native/Ashes2009Native.app`. The build in
`build/native-local-app-build.log` succeeds, including `codesign --verify
--deep --strict`; an independent verification also passes. The obsolete
Desktop bundle is retained but is not the verified output.

`--fault-dump` now also records bounded guest stack/register memory on host
faults, using signal-safe raw reads within the mapped arena. For targeted,
read-only function diagnostics, `tools/probe_native_boot.py --trace-calls
FUN_004627e0,FUN_004627f0` enables the profiling dispatcher and records exact
function entries/returns, registers and eight bounded entry-stack words.
This instrumentation affects timing and must be disabled for FPS measurement.
The broad write watch in `boot-beetbjdx` was stopped because backtracing every
write made archive decoding too slow; targeted tracing replaces that experiment.

For longer match checks, the probe accepts up to 3600 seconds. `--control`
keeps the game running after a startup script without quit. Atomically replace
the isolated run's `commands.script` with ordinary smoke keyboard/capture
commands; each different batch runs once, after the previous batch finishes.
Use a unique dump name per batch to retain evidence and acknowledge completion.
The host polls only between batches and keeps the existing bounded parser.
Named captures now log real wall nanoseconds plus submitted/completed frame
counters, allowing measurement of visually confirmed gameplay intervals.
`boot-vh8fo63e` verifies live control: successive unique keyboard/capture
batches execute once and retain their images and timing counters until the
original-game missing-method failure. No input continues after that run exits.
`tools/drive_native_match.py` supplies keyboard batches, retains frame/OCR
evidence and stops input on an observed result screen for independent review.
It never changes game memory or scores. A run budget ending without that
screen reports failure rather than claiming a completed match.
Its optional `--pipe-captures` uses temporary POSIX IPC endpoints to read
host captures directly into retained PNGs, avoiding large temporary disk PPMs
on longer match runs. Startup captures remain ordinary PPM files.

Remaining milestones: bowl/play actual deliveries, match completion and native gameplay
performance measurement, then browser build, Chrome match/FPS verification,
phone controls/memory checks and packaging.

## Reproduce the setup

Run commands from `/Users/micky/Desktop/OYT/ashes-recomp`.
The local kit baseline is commit `560a8a8`, with instruction fixes on branch
`codex/ashes-native-bringup`. Generated code and game binaries are private
inputs, excluded from source control.

```sh
python3.12 -m venv .venv-native
uv pip install --python .venv-native/bin/python -r kit/requirements-dev.txt
export PATH="$PWD/.venv-native/bin:$PATH"
```

`game.toml` pins the installed executable's SHA-256, memory layout and eight
auxiliary DLLs. Original game files are never edited. `original/native-game`
contains a separate executable copy and prepared DLL copies, with a symlink
to the original `final` asset directory and `videos` directory.

```sh
.venv-native/bin/python tools/audit_imports.py
.venv-native/bin/python tools/prepare_modules.py
.venv-native/bin/python tools/analyze.py
.venv-native/bin/python tools/analyze_modules.py
.venv-native/bin/python tools/prepare_native_listings.py
.venv-native/bin/python tools/prepare_dispatch_roots.py
```

Module preparation needs the local Wine installation recorded in its script
and UPX to unpack a private analysis copy of FMOD. It verifies the source
hashes remain unchanged and checks rebasing by an exact reverse relocation.
Review regenerated `build/import-audit/modules.toml` against `game.toml` if
changing the source DLLs.

Ghidra's main-game export finished with 36,137 function listings and 36,093
successful pseudocode exports. Failed pseudocode exports retain assembly;
pseudocode is analysis material, not compilable game source.

## Validation and build

All eight auxiliary DLLs translated without unmodelled-instruction failures or
reported jump-table gaps. That establishes translation coverage, not correct
execution or audio. The initial startup input map passed strict translation:
48,517 emitted function bodies, 62,437 entries, 1,183 decoded jump-table sites,
and no reported failures, unmodelled instructions or table gaps. The
first ARM64 executable linked and executed the game's startup, then crashed
after its 400 MiB allocation exceeded the original 176 MiB heap. Its evidence
is `build/native-boot/boot-8_250o6c/boot.log`; no frames were presented.
The replacement configuration reserves a 1 GiB heap at `0x20000000..0x60000000`,
above the reserved stack/shims and every DLL, inside a 1.5 GiB virtual arena.
This is a Mac bring-up configuration, not a verified phone memory budget.
Native menus, gameplay and browser-native performance remain unverified.
The expanded-heap Metal smoke executable linked and passed the original
allocation point. Its next boot (`build/native-boot/boot-weo8p6xh`) stopped
after returning deallocator continuations were treated as unknown calls.
The translator had classified the game's jump-only deallocator thunk as
non-returning because another Ghidra listing ended on a call to it. Return
contracts now propagate through direct and imported jump thunks. A synthetic
driver test verifies recovery of the missing ADD ESP cleanup; 183 focused
driver/non-return checks pass. The regeneration/build/retest is recorded in
`build/native-returning-thunk-build.log` and
`build/native-returning-thunk-boot-summary.log` when the next run finishes.
Clang's legacy GVN pass spent over 25 minutes on a recovered large-function
source. The opt-in `--large-source-memoryssa` build switch selects MemorySSA
GVN for generated files larger than 512 KiB while preserving `-O2`; other files
reuse their existing objects. The formerly stalled 18 MiB source compiled
successfully in about nine minutes with this option. The continuation build
uses four jobs, retaining completed objects, and logs to
`build/native-game-four-job-build.log`; its successful build is followed
automatically by the bounded headless boot probe (the failed run above). Earlier compiler diagnostics
remain in `build/native-game-memoryssa-build.log`.
The current expanded-heap GPU-host build is `build/native-expanded-heap-build.log`.
That build is historical now; the current continuation-aware build is
`build/native-continuable-raise-build.log`, with its queued boot result in
`build/native-continuable-raise-boot-summary.log`.
Large multi-entry functions now retain one non-inlined shared body, avoiding
repeated compiler analysis/cloning across their entry wrappers. Ordinary
functions and the always-inlined guest-memory helpers keep normal optimization.
The two flags select the alternative GVN analysis documented in the
[LLVM 21 implementation](https://github.com/llvm/llvm-project/blob/release/21.x/llvm/lib/Transforms/Scalar/GVN.cpp).
The two graphics/runtime additions (`ucrtbase` and `d3dx9_30`) also passed a
native integration probe: the real D3DX code read all seven expected fields
from an authored DDS file. UCRT initialization first failed because the PEB's
process-heap field was zero; the runtime now exposes its actual process-heap
handle there. Created threads share that same PEB.

The instruction and discovery changes passed 380 focused translator checks.
The 24 native CTest entries passed using the stub configuration, but its
`runtime_tests` entry skips image-backed checks when no executable is present.
Against the real authored graphics fixture, `runtime_tests` executed 1,412
checks with 27 failures and three skips. The new PEB and extended
critical-section initialization/ownership/deletion checks all passed. The
remaining full-suite failures include game-specific resource, timing, import
coverage and stack assumptions; this is not a passing full runtime suite.
The full fixture suite also cannot compile its unrelated `host_tests` target
without game-specific timing globals. `--native-suite runtime_tests` selects
the runtime binary without inventing those globals. None of these checks
establish original-game execution. Unicorn does not model FISTTP's
exception flags and invalid stores correctly; the tests explicitly separate
valid-value differential comparisons from architectural invalid-value checks.

```sh
.venv-native/bin/python -m pytest -q kit/tools/recomp/tests/test_translate_insns.py
.venv-native/bin/python tools/test.py --native --game-dir "$PWD/kit/games/stub" --jobs 2
.venv-native/bin/python tools/build.py --regenerate --target headless --large-source-memoryssa --jobs 2
```

The previously successful `--stub` build only checked that the host links.
It cannot run the original game.

After the real headless build completes, run a bounded startup capture:

```sh
.venv-native/bin/python tools/probe_native_boot.py --seconds 30
# After building the smoke target, use its offscreen GPU and a timed frame dump:
.venv-native/bin/python tools/probe_native_boot.py --gpu --seconds 30
```

Each run gets an isolated profile, log, frame directory and JSON result under
`build/native-boot/`. Add `--trace` when diagnosing import-call order. This
headless host does not provide the smoke host's offscreen GPU renderer;
inspect startup failures here, then use the `smoke` target for rendered menus
and scripted input. A capture or exit code alone never establishes gameplay.

The returning-thunk fix passed its real boot: no unknown targets or heap
refusals remained. Subsequent runs exposed Winsock ordinal argument cleanup
and then the standard thread-name software exception (`0x406d1388`). Winsock
startup, cleanup and local-only HOSTENT metadata now have proper x86 bindings;
external DNS remains unavailable. The focused platform suite passes 23 checks.
Software SEH continuation now preserves an unchanged context at the existing
RaiseException call boundary; edited contexts, non-continuable exceptions and
hardware-fault continuation still fail explicitly. Native SEH checks pass.
RaiseException no longer unconditionally truncates translated code. These
changes are rebuilding before another real GPU boot test. No rendered menu
or improved gameplay FPS has been verified.

`[translate] chunk_bytes = 1048576` keeps whole bodies together but avoids
combining many large functions into one exceptionally slow compilation unit.

The first real boot also identified missing CRT startup APIs. Atomic compare-
exchange, reversible pointer encoding, locale-name conversion, bounded string
pointer checks, NT system time and the Wine diagnostic ABI now pass 16 focused
native checks. Reproduce them without running game-specific resource tests:

```sh
.venv-native/bin/python tools/test.py --compile-only --native-suite runtime_tests --game-dir "$PWD/probes/fmod-graphics" --jobs 2
probes/fmod-graphics/build/recomp/runtime_tests --platform-contracts
```

The smoke host now reports unavailable game counters and disables entity
scans when no adapter is configured. Keyboard, mouse and frame-capture scripts
do not require another game's entity or timing addresses.

An authored integration fixture calls the actual translated FMOD DLL to
create a system, check version 4.22.11 and release it. This passed on native
ARM64 after fixing DLL import binding order. The initial failure and the
successful run are recorded in `build/fmod-probe-before-binding-fix.log` and
`build/fmod-probe-run.log`. The fixture also exercises executable-to-DLL
static imports and dynamic export lookup. It is not a game or audio test:

```sh
.venv-native/bin/python tools/prepare_fmod_probe.py
.venv-native/bin/python tools/build.py --game-dir "$PWD/probes/fmod" --regenerate --target headless --jobs 2
.venv-native/bin/python tools/test_fmod_probe.py
```

The probe also passed after unloading and reloading FMOD, verifying that
the reload snapshot retains bound DLL imports. It now calls the game's exact
FMOD C++ version/release exports, including their stack-based object ABI.
The current fully dynamic fixture passed after the static-startup changes:
two successful process attaches, one detach, version/create/release success
and guest exit code zero, recorded in `build/fmod-probe-run.log`.
All original game files
remain unchanged. For navigation through the game map, run
`.venv-native/bin/python tools/summarize_map.py`; its output is
`build/code-map/CODE-MAP.md` and a machine-readable imported-call index.

The optional graphics probe adds a small authored DDS image and checks all
seven fields returned by the real D3DX image-info function. Its expected
layout follows Microsoft's [D3DXIMAGE_INFO documentation](https://learn.microsoft.com/en-us/windows/win32/direct3d9/d3dximage-info).
It does not establish rendered texture correctness:

```sh
.venv-native/bin/python tools/prepare_fmod_probe.py --graphics
.venv-native/bin/python tools/build.py --game-dir "$PWD/probes/fmod-graphics" --regenerate --target headless --jobs 2
.venv-native/bin/python tools/test_fmod_probe.py --graphics
```

The successful native DDS/FMOD run is in `build/graphics-probe-run.log`.
This fixture now initializes all eight prepared DLLs through the static
dependency graph before its entry point, and checks the CRT's initialized
command-line data before explicitly loading FMOD. All eight DLL entry points
returned success, followed by FMOD and DDS checks and guest exit code zero.
It exercises the Wine MSVCP80 requirement for a real critical-section debug
record; it does not establish game initialization or rendered frames.
The full-game strict discovery converged after 16 rounds, then stopped at
six jump-table checks. A clamp/remapping fix now derives the real game
table's 81 byte-index cases and 12 distinct targets, avoiding a bogus target
read from adjacent byte-table data. Five table-shaped sites in auxiliary
sections require comparison against the working game's runtime state.

The runtime now initializes statically imported DLLs in dependency order
before the executable starts. The probe checks an actual CRT data export
(`_acmdln`) before any explicit `LoadLibrary` call. This passed with FMOD/CRT
startup and DDS parsing; an expanded probe is checking all eight pinned DLLs.
The basic FMOD fixture uses only dynamic linking so its unload/reload check
remains distinct from the static-startup test.

`tools/preflight_instructions.py` inventories listed-function emission errors
without waiting for the discovery pass. It found 116 errors, all in `Stext`,
`Sdata` and `.securom`, with none in the main `.text` section. This is an
instruction-emission diagnostic, not proof those sections execute correctly.

Native startup inputs are now derived under `analysis/native-inputs/` from
the complete export, using the recorded code-page metadata in
`native-inputs/startup-pages.json`. The manifest contains addresses and
provenance, not copied game code. It retains `.text` and observed startup
decoder pages, while preserving the complete map in `analysis/decompiled/`.
The startup jump target was read from the working game's memory and is
declared explicitly in `game.toml`. Opaque sections are excluded only from
speculative pointer scans; direct calls, declared entries and table-target
recovery still apply. This is a startup coverage choice to test in the real
game, not a claim of complete game-mode coverage.

The local kit fixes are also captured as source in
`patches/recomp-kit-ashes.patch`, against commit `560a8a8`. Apply that patch
only to a clean checkout of that baseline; the current `kit/` already contains
the changes. This preserves the changes even though the local kit clone is
excluded from the parent repository.
Refresh it with `.venv-native/bin/python tools/snapshot_kit_patch.py`, which
includes the new diagnostic source and reverse-checks the patch against the
working tree without modifying the index or applying it.

Current logs and machine-readable translation reports live under `build/`;
the fixture has its own `probes/fmod/build/`. Do not use allow-unmodelled or
allow-table-gaps to present an incomplete translation as a working port.
