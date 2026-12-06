#!/usr/bin/env python3
"""The lowered words of a program's stages are let go once a pick finds its program made, and read again from the game's
memory before a new translation of the same serial (RX_VK_SLIM_CODES, gpu/vk/vk_shader.cpp). Checked in the source: the
translator reads Code::code out of range as zeros (the environment's ReadInstruction), so a translation from a stage without
its words would make a wrong shader and say nothing."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def block(text, start):
    i = text.index(start)
    depth, j = 0, text.index("{", i)
    while True:
        depth += text[j] == "{"
        depth -= text[j] == "}"
        if not depth:
            return text[i:j + 1]
        j += 1


def main():
    shader = (ROOT / "gpu/vk/vk_shader.cpp").read_text(encoding="utf-8")
    programs = (ROOT / "gpu/vk/vk_programs.cpp").read_text(encoding="utf-8")
    slim = block(shader, "void codes_slim(uint64_t serial) {")
    whole = block(shader, "bool codes_whole(const NvnState& s) {")
    pick = block(shader, "const Program* program_pick(const NvnState& s, ProgramKind kind, const uint8_t color_types[8]) {")
    mesh = block(shader, "const Program* mesh_program_locked(const NvnState& s, const uint8_t color_types[8]) {")
    on = block(shader, "bool slim_codes_on() {")
    for text, needle, why in (
            (on, "#ifdef __PROSPERO__\n        return true;\n#else\n        return false;", "the words are let go off the console by default"),
            (on, 'getenv("RX_VK_SLIM_CODES")', "no switch"),
            (slim, "if (!slim_codes_on()) return;", "the words go with the switch off"),
            (slim, "c = std::make_shared<const Code>(std::move(head));", "a shared stage is changed in place: a translation under way reads it"),
            (whole, "same = again[i]->key == v[i]->key && again[i]->stage == v[i]->stage;", "stages read again are not checked against the first ones"),
            (whole, "return false;", "other stages than the first ones are translated"),
            (pick, "if (!codes_whole(s)) return nullptr;", "a pick translates from stages without their words"),
            (mesh, "if (!codes_whole(s)) return nullptr;", "a mesh pick translates from stages without their words"),
            (programs, "the lowered words of %lld stages let go", "the census does not count them")):
        if needle not in text:
            raise SystemExit("FAIL: " + why + " (looked for: " + needle + ")")
    for name, text in (("program_pick", pick), ("mesh_program_locked", mesh)):
        if text.index("codes_slim(s.prog.serial);") > text.index("miss_note("):
            raise SystemExit("FAIL: %s lets the words go on a miss" % name)
        if text.index("if (!codes_whole(s)) return nullptr;") > text.index("std::make_unique<Program>()"):
            raise SystemExit("FAIL: %s makes the program before it has the stages whole: a failed read leaves it never ready" % name)
        if text.count("return p.get();") and "if (!p->ready.load(std::memory_order_acquire)) return p.get();" in text.split("codes_slim(s.prog.serial);")[1]:
            raise SystemExit("FAIL: %s: order of the variants' checks changed" % name)
    print("stages' lowered words: let go after a pick finds the program made, read again and checked before a new translation")


if __name__ == "__main__":
    main()
