"""On the console the Threaded rendering row's render thread follows the console's kind: a PS5 Pro runs it, a base PS5 does not.

The render thread reads the buffer pools from behind the game; they have no mirrors on the console. A PS5 Pro keeps those
reads right (the frame ahead is safe there), a base PS5 hung doing it (#40). The console answers which it is through
sceKernelHasNeoMode/sceKernelIsNeoMode (host/ps5/platform.c, MkwVkHost.console_pro), and the row reads it: on the Pro
Auto and On are the render thread and the recorder thread; on a base PS5, or one whose model did not read, they are the
recorder thread alone (#44). Source checks, no game and no compiler.

python -I -B tests/test_ps5_recorder_row.py
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    replay = (ROOT / "gpu" / "vk" / "vk_replay.cpp").read_text(encoding="utf-8")
    menu = (ROOT / "gpu" / "vk" / "vk_menu.cpp").read_text(encoding="utf-8")
    api = (ROOT / "gpu" / "vk" / "vk_api.h").read_text(encoding="utf-8")
    backend = (ROOT / "host" / "rx_backend.c").read_text(encoding="utf-8")
    platform = (ROOT / "host" / "ps5" / "platform.c").read_text(encoding="utf-8")
    host = (ROOT / "host" / "hos_main.c").read_text(encoding="utf-8")
    docs = (ROOT / "docs" / "PS5.md").read_text(encoding="utf-8")
    mode = replay[replay.index("int render_thread_mode() {"):]
    mode = mode[:mode.index("\n}\n")]
    choice = menu[menu.index("static const threaded::Choice& threaded_choice() {"):]
    choice = choice[:choice.index("\n}\n")]
    ps5 = choice[choice.index("#ifdef __PROSPERO__"):choice.index("#endif")]
    pro_fn = platform[platform.index("int\nplatform_is_pro(void)"):]
    pro_fn = pro_fn[:pro_fn.index("\n}\n")]
    checks = [
        # (this tree's row has two halves, threaded_rendering.h: the render thread's reader asks the menu for its half)
        ("return e ? atoi(e) : menu_render_thread() ? 1 : 0;" in mode, "the render thread's mode does not ask the row's render half"),
        ("rec::g_setting_thread = menu_recorder_thread" in replay, "the row's On does not reach the recorder"),
        # (the console's kind comes through the host: an API version for it, the slot, and the host filling it from the platform)
        ("MKWVK_API_VERSION 49" in api, "vk_api.h: no version 49, the console's kind"),
        ("int (*console_pro)(void);" in api, "vk_api.h: MkwVkHost has no console_pro"),
        ("host_console_pro," in backend, "rx_backend.c: the host does not fill console_pro"),
        ("return platform_is_pro();" in backend, "rx_backend.c: console_pro does not answer platform_is_pro()"),
        # (the platform answers from libkernel's Neo mode calls, not libkernel_sys's model name, which a title cannot import)
        ("sceKernelHasNeoMode" in pro_fn and "sceKernelIsNeoMode" in pro_fn,
         "platform.c: the console's kind is not from sceKernelHasNeoMode/sceKernelIsNeoMode"),
        # (the row: the Pro runs both threads, everything else the recorder thread alone; Auto's safety and the test switch stay)
        ("const bool both = pro == 1 && unsafe == nullptr;" in ps5, "the console's choice does not make the Pro the render thread's"),
        ("threaded::Choice{both, true," in ps5, "the console's choice does not set both threads from `both`"),
        ("RX_VK_ASYNC" not in ps5, "the console's choice reads RX_VK_ASYNC: the row's answer alone, off the switch"),
        ('{"RX_VK_DESC_POOL_DIV", "8"}' in host, "the console's descriptor pools are no longer an eighth"),
        ("RX_VK_RECORDER" not in host, "hos_main.c sets a recorder switch on the console"),
        ("## Threaded rendering" in docs and "PS5 Pro" in docs and "recorder thread alone" in docs,
         "docs/PS5.md does not say what the row is on the Pro and on a base PS5"),
    ]
    bad = [why for ok, why in checks if not ok]
    if bad:
        raise SystemExit("FAIL: " + "; ".join(bad))
    print("PASS: the console's Threaded rendering: the Pro runs the render thread, a base PS5 the recorder thread alone")


if __name__ == "__main__":
    main()