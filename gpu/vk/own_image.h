// (PS5) Which images get memory of their own (a memory object each) rather than a place in the pools' blocks.
// SPDX-License-Identifier: GPL-3.0-or-later
//
// A block goes back to the console only once everything in it is gone; an image's own memory goes back the moment the
// image does. Two rules:
//   memory short (less free than the textures' reserve): any image of kShortPixels and up
//   from the start: an image of the switch's size and up that is not a sampled texture's (a render target, an
//                   upscaler's or frame generation's image). Those are made and let go all the time, and what the game
//                   let go of them stayed in the blocks.
// Measured on a PS5 Pro (2026-11-20, Castle Town, 3840x2160, the 3D at 67 %, three interleaved runs of 150 s each):
//   in the blocks:  1,818 / 1,907 / 1,888 MiB free at the end, 37.3 / 36.9 / 37.1 fps, 672-800 MB of render target
//                   blocks for 434-456 MB of images, 138-142 memory objects
//   of their own:   2,054 / 2,096 / 2,043 MiB,                 36.5 / 36.2 / 36.4 fps, 96-128 MB of those blocks,
//                   173-192 memory objects
// The lowest free memory of a run is about the same (at the peak the blocks are full): what changes is what comes back.
// Sampled textures stay in the blocks while memory is plenty: thousands of them, a memory object each would pass what
// the driver allows (~4096), and their pool is compacted.
#pragma once

namespace mkwvk::own_image {

inline constexpr unsigned long long kShortPixels = 256ull << 10;
inline constexpr int kDefaultKpx = 256;   // (RX_VK_OWN_IMAGE_KPX, in thousands of pixels; 0: only once memory is short)

constexpr unsigned long long pixels_from(int kpx) { return kpx > 0 ? (unsigned long long)kpx << 10 : 0; }

constexpr bool wanted(unsigned long long pixels, bool textures, bool memory_short, unsigned long long own_pixels) {
    if (memory_short && pixels >= kShortPixels) return true;
    return !textures && own_pixels && pixels >= own_pixels;
}

}   // namespace mkwvk::own_image
