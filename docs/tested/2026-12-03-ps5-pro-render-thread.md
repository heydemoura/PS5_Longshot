| Date | Build | OS / desktop | GPU / driver | CPU / RAM | Settings | Where | Result |
|---|---|---|---|---|---|---|---|
| 2026-12-03 | this change (PS5 Pro render thread by Neo mode) against `main` (6912d9a3) | The console itself: PS5 Pro, CFI-7114, title at 1080p | RADV on the Pro's RDNA (PS5_Vulkan), the console's driver | Zen 2, 16 threads | The console's defaults: Auto threaded rendering, frame generation off, sound on, the autosave loaded by timed presses (`ps5/tools/play-run.sh`), the real controller not read (`HOS_PS5_NO_PAD` through the switch the run tool sets) | Kokiri Forest from the autosave (Link outside his house, the camera still), 100 s and 200 s runs on the console | **39.8 fps** with the recorder thread alone (Auto before this change; the replay 19.7 ms a frame; the GPU 8.9 ms; the frame waits on the CPU) against **45.9 to 46.5 fps** with the render thread and the recorder thread (the replay 21.4 ms a frame; the GPU 8.9 ms). Present intervals: the 22-30 ms bucket fell from ~196 of 200 presents to ~90, the 17.8-22 ms bucket rose from 0 to ~135. No fault in either; 200 s at 46 fps with none. Memory: 3,244 MiB free at the end with the render thread against 2,790 with the recorder thread alone (the runs differ in how far the save had loaded: not a like-for-like count). |

The render thread is safe only on the Pro: a base PS5 hung with it in #40's tests (the buffer pools have no mirrors, so a
replay behind the game reads memory the game has moved on from). The console's kind is read through `sceKernelHasNeoMode`
and `sceKernelIsNeoMode` (`host/ps5/platform.c`), the Neo mode calls a title may make; the model-name call is
`libkernel_sys`'s, which a title does not load.

The renderer at `-O3` (the Vulkan back end, `ps5/build.py`), which is the frame's bound once the render thread runs (Kokiri
Forest: 20.2 ms of replay against 8.9 ms of GPU): **47.2 to 47.4 fps** (two 150 s runs), the replay 20.2 ms a frame, the
draw phase 14.2 ms, descriptors 5.1 ms. `-O3` on the host and the hot lifted units as well added nothing (47.0 to 47.3
fps): only the renderer's is taken.

Runs: `work/runs/baseline1.*` (recorder thread alone, 39.8 fps), `work/runs/async2.*` and `work/runs/proauto1.*` (render
thread and recorder thread, 45.9 and 46.3 fps), `work/runs/o3run.*`, `work/runs/o3run2.*`, `work/runs/o3final.*` (with the
renderer at -O3, 47.3 and 47.4 fps). Not measured: a base PS5 with this build (the console here is a Pro), and Hyrule
Castle Town.
