// (PS5) How small a decoded ASTC texture is made for the console's free memory, and when one made small is made again.
// SPDX-License-Identifier: GPL-3.0-or-later
//
// The port had one step: under the textures' reserve (1,024 MiB) free a new texture was made at 128 texels across at most
// (32 under half the reserve), and made again at its own size above a reserve and a quarter, two every ten presents. A walk
// through Hyrule Castle Town spent three minutes under the reserve: 6,000 textures made at 128, 36 made again, the picture
// plainly low until the title ran out of memory anyway. In steps the saving starts while there is still memory, and what is
// seen is 512 or 256 before it is 128:
//     two reserves or more free: its own size      one and a half to two: 512
//     one to one and a half: 256                   half to one: 128 (as before)      under half: 32 (as before)
// A texture made under a cap is made again when the cap for the memory left, a quarter of a reserve taken off it so that it
// does not go back and forth at a line, is larger than the one it was made under: a step at a time as memory comes back.
// The governor (RX_VK_TEX_GOV=1, tex_gov.h) stands in for these steps where it is on.
// Pure, for tests/test_ps5_tex_press.py.
#pragma once

namespace mkwvk::tex_press {

/// The most texels across for room bytes free; 0: no cap (line: the textures' reserve)
constexpr unsigned cap(unsigned long long room, unsigned long long line) {
    if (room >= 2 * line) return 0;
    if (room >= line + line / 2) return 512;
    if (room >= line) return 256;
    return room >= line / 2 ? 128 : 32;
}
/// The cap a texture made small is made again at: that of the room less a quarter of the line
constexpr unsigned cap_back(unsigned long long room, unsigned long long line) {
    return cap(room > line / 4 ? room - line / 4 : 0, line);
}
/// Whether one made under the cap `made` is made again now that the cap is `now`
constexpr bool larger(unsigned now, unsigned made) { return made && (!now || now > made); }

}   // namespace mkwvk::tex_press
