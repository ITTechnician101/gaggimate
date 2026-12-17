#!/usr/bin/env python3
"""Build the display simulator (env:display-sim) as WebAssembly so the round display runs in a browser.

Same sources and flags as [env:display-sim], compiled with Emscripten (SDL2 port) instead of the host
compiler. The embedded WebUI and its socket server stay out: the browser has no listening sockets.

Needs: Emscripten (emsdk), one device build first (`pio run -e display`) for the libdeps, the generated
nanopb sources and src/version.h.

    python sim/wasm/build.py [--emsdk C:/dev/_tools/emsdk] [-j 16]

Output: sim/wasm/out/display.{js,wasm}, served next to sim/wasm/index.html.
"""
import argparse
import concurrent.futures
import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "sim" / "wasm" / "out"
OBJ = ROOT / ".pio" / "build" / "display-wasm"
LIBDEPS = ROOT / ".pio" / "libdeps" / "display"
NANOPB_GEN = ROOT / ".pio" / "build" / "display" / "nanopb" / "generated-src"

# Mirrors the build_src_filter excludes of [env:display-sim], plus the socket web server and its blob.
EXCLUDE = {
    "src/display/main.cpp",
    "src/display/plugins/MQTTPlugin.cpp",
    "src/display/plugins/HomekitPlugin.cpp",
    "src/display/plugins/mDNSPlugin.cpp",
    "src/display/plugins/NetworkWatchdogPlugin.cpp",
    "src/display/plugins/WifiStaWatchdogPlugin.cpp",
    "src/display/plugins/BLEScalePlugin.cpp",
    "src/display/plugins/ImprovPlugin.cpp",
}
EXCLUDE_DIRS = ("src/display/drivers/", "src/display/webassets/", "sim/wasm/")


def sources():
    files = []
    for base in ("src/display", "sim"):
        for p in sorted((ROOT / base).rglob("*")):
            rel = p.relative_to(ROOT).as_posix()
            if p.suffix not in (".c", ".cpp") or rel in EXCLUDE or rel.startswith(EXCLUDE_DIRS):
                continue
            files.append(p)
    files += sorted((LIBDEPS / "lvgl" / "src").rglob("*.c"))
    files += [LIBDEPS / "Nanopb" / f for f in ("pb_common.c", "pb_encode.c", "pb_decode.c")]
    files += [NANOPB_GEN / "gaggimate.pb.c", ROOT / "sim" / "wasm" / "web_ui_blob_stub.cpp"]
    return files


def flags():
    inc = [
        ROOT / "sim/platform", ROOT / "sim/platform/arduino", ROOT / "sim/comms", ROOT / "sim/driver",
        ROOT / "sim/web", ROOT / "src", ROOT / "src/display", LIBDEPS / "lvgl", LIBDEPS / "ArduinoJson/src",
        LIBDEPS / "Nanopb", NANOPB_GEN,
    ]
    return [
        "-O2", "-sUSE_SDL=2", "-DGAGGIMATE_SIM", "-DGAGGIMATE_WASM", "-DLV_CONF_INCLUDE_SIMPLE",
        f'-DLV_CONF_PATH={(ROOT / "src/display/lv_conf.h").as_posix()}', "-DLV_CONF_SUPPRESS_DEFINE_CHECK",
        "-DDISABLE_ALL_LIBRARY_WARNINGS", "-DCORE_DEBUG_LEVEL=0", "-DARDUINO=10812", "-w",
    ] + [f"-I{p.as_posix()}" for p in inc]


def up_to_date(obj: Path, dep: Path) -> bool:
    """True if obj is newer than its source and every header recorded in its -MMD dependency file."""
    if not obj.exists() or not dep.exists():
        return False
    built = obj.stat().st_mtime
    text = dep.read_text(errors="ignore").replace("\\\n", " ")
    files = text.split(":", 1)[1] if ": " in text else ""
    # Paths may contain drive colons and escaped spaces; split on unescaped whitespace.
    for f in re.split(r"(?<!\\)\s+", files.strip()):
        p = Path(f.replace("\\ ", " "))
        if f and (not p.exists() or p.stat().st_mtime > built):
            return False
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--emsdk", default=os.environ.get("EMSDK", "C:/dev/_tools/emsdk"))
    ap.add_argument("-j", type=int, default=os.cpu_count() or 8)
    args = ap.parse_args()

    ext = ".exe" if os.name == "nt" else ""
    emcc = Path(args.emsdk) / "upstream" / "emscripten" / f"emcc{ext}"
    empp = Path(args.emsdk) / "upstream" / "emscripten" / f"em++{ext}"
    if not emcc.exists():
        sys.exit(f"emcc not found at {emcc} (install emsdk or pass --emsdk)")
    for need in (LIBDEPS / "lvgl", NANOPB_GEN / "gaggimate.pb.c", ROOT / "src/version.h"):
        if not need.exists():
            sys.exit(f"missing {need}: run `pio run -e display` once first")

    OBJ.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    base = flags()

    def compile_one(src: Path):
        cxx = src.suffix == ".cpp"
        cmd = [str(empp if cxx else emcc), *base, *(["-std=gnu++17"] if cxx else []), "-c", str(src)]
        tag = hashlib.sha1((str(src) + " ".join(cmd)).encode()).hexdigest()[:10]
        obj = OBJ / f"{src.stem}-{tag}.o"
        dep = obj.with_suffix(".d")
        if up_to_date(obj, dep):
            return obj, None
        r = subprocess.run([*cmd, "-MMD", "-MF", str(dep), "-o", str(obj)], capture_output=True, text=True)
        return obj, (r.stderr if r.returncode else None)

    srcs = sources()
    print(f"compiling {len(srcs)} files")
    objs, failed = [], 0
    with concurrent.futures.ThreadPoolExecutor(args.j) as pool:
        for obj, err in pool.map(compile_one, srcs):
            objs.append(obj)
            if err:
                failed += 1
                print(err)
    if failed:
        sys.exit(f"{failed} file(s) failed")

    link = [
        str(empp), *objs, "-O2", "-sUSE_SDL=2", "-sASYNCIFY", "-sASYNCIFY_STACK_SIZE=65536",
        "-sALLOW_MEMORY_GROWTH", "-sINITIAL_MEMORY=67108864", "-sSTACK_SIZE=1048576",
        "-sFORCE_FILESYSTEM", "-sEXPORTED_RUNTIME_METHODS=['callMain','FS']", "-sENVIRONMENT=web", "-o", str(OUT / "display.js"),
    ]
    # Response file keeps the command line under the Windows limit.
    rsp = OBJ / "link.rsp"
    rsp.write_text("\n".join(f'"{Path(o).as_posix()}"' for o in objs))
    link = [link[0], f"@{rsp}", *link[1 + len(objs):]]
    subprocess.run(link, check=True)
    print(f"done: {OUT / 'display.js'}")


if __name__ == "__main__":
    main()
