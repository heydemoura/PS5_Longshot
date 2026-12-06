// (PS5) Which gives way first as the console's free memory runs short: the textures' sharpness or frame generation.
// SPDX-License-Identifier: GPL-3.0-or-later
//
// Both rules go by a line of free direct memory, the textures' reserve: new textures are made small in steps from twice
// the line down (tex_press.h), and frame generation steps down to the built-in one under the line and off under half of
// it (fg_by.h level_next). So the textures went first, whatever the player would rather keep. The row "When memory runs
// short" names which goes first; the other's line is moved, not its rule:
//   textures first (as it was)   textures by the line, frame generation by the line
//   frame generation first       frame generation by twice the line (the built-in one under two lines, off under one),
//                                textures by half the line (512 under one line, 256 under three quarters, ...)
// Pure, for tests/test_ps5_mem_first.py.
#pragma once

namespace mkwvk::mem_first {

enum : int { kTextures = 0, kFramegen = 1 };

constexpr unsigned long long tex_line(int first, unsigned long long reserve) {
    return first == kFramegen ? reserve / 2 : reserve;
}
constexpr unsigned long long fg_line(int first, unsigned long long reserve) {
    return first == kFramegen ? reserve * 2 : reserve;
}

}   // namespace mkwvk::mem_first
