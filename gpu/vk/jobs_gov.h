// (PS5) How many of the background workers (vk_jobs.cpp: shader translation, pipeline builds) may run a job at once, by the
// console's free direct memory. The port had two, fixed: each translation in flight holds its own working memory, and four at
// once ran the title out of memory when an area's shaders came in with the game's own memory at its peak. But two leave the
// processor idle while a new area's pipelines are built: measured on a PS5 Pro (Hyrule Castle Town from a save, every cache
// off, 150 s, two runs each), the replay thread stood waiting for pipelines 53.3 and 50.1 s with two workers, 33.4 and 38.4 s
// with four (43.0 with six: the queue was empty by then, the waits are a chain on the replay thread). So four where there is
// memory to spare, two where there is less, one under the textures' reserve; each step up asks for a quarter of the line
// more than the step down, so the number does not flap at a line.
#pragma once

namespace mkwvk::jobs_gov {

inline constexpr int kMost = 4;

/// The workers allowed for room bytes free, from now allowed: line is the textures' reserve (vk_texture.cpp ps5_tex_reserve)
constexpr int next(int now, unsigned long long room, unsigned long long line) {
    const unsigned long long up = line / 4;
    if (room < line) return 1;
    if (now <= 1) return room >= line + up ? 2 : 1;
    if (room < 2 * line) return 2;
    if (now <= 2) return room >= 2 * line + up ? kMost : 2;
    return kMost;
}

}   // namespace mkwvk::jobs_gov
