#!/usr/bin/env python3
"""fionn-custom: regenerate the icon set (Game Icons, Wi-Fi/Bluetooth from Phosphor) for display and WebUI.

Display: writes src/display/ui/fionn/icons/fionn_icons.{c,h}. The header redirects the generated EEZ
`img_*` symbols to `fionn_img_*`; eez/images.h includes it, so the generated screens stay untouched. Every
icon keeps canvas size, colour format and optical bounds of the stock image it replaces.
WebUI: writes web/src/fionn/icons.js, which web/src/fionn/vite-icons.js serves in place of Font Awesome.

Needs Python + Pillow, Node + `npm i @iconify-json/game-icons @phosphor-icons/core@2 @resvg/resvg-js` in --tools.

    python scripts/fionn_icons.py [--tools C:/dev/_tools/icons]
"""
import argparse
import io
import json
import re
import subprocess
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
STOCK = ROOT / "src/display/ui/default/eez/images"
OUT = ROOT / "src/display/ui/fionn/icons"
WEB = ROOT / "web/src/fionn/icons.js"

# EEZ image -> Game Icons name, or "ph:<name>" for Phosphor. Images not listed keep the stock artwork.
DISPLAY = {
    "battery_exclamation_20x20": "battery-25",
    "bluetooth_alt_20x20": "ph:bluetooth-light",
    "broom": "broom",
    "check_40x40": "check-mark",
    "clock_40x40": "stopwatch",
    "clock_future_past_40x40": "backward-time",
    "coffee_bean_80x80": "coffee-beans",
    "coffee_beans_three_40x40": "coffee-beans",
    "equality_40x40": "kitchen-scale",
    "flowmeter": "valve",
    "high_temperature_alert_20x20": "thermometer-hot",
    "info_40x40": "info",
    "link_slash_alt_20x20": "unplugged",
    "mug_hot_alt_80x80": "coffee-cup",
    "pause_40x40": "pause-button",
    "play_40x40": "play-button",
    "power_40x40": "power-button",
    "raindrops_80x80": "droplets",
    "raindrops_filled_20x20": "droplets",
    "refresh_20x20": "cycle",
    "settings_40x40": "cog",
    "settings_80x80": "cog",
    "tachometer_fast_40x40": "speedometer",
    "tap_48x48": "click",
    "thermometer_half_40x40": "medical-thermometer",
    "wifi_20x20": "ph:wifi-high-light",
    "wind_40x40": "heat-haze",
    "wind_80x80": "heat-haze",
}

# Font Awesome export -> icon. Anything not listed stays Font Awesome.
WEBUI = {
    "faBluetoothB": "ph:bluetooth-light",
    "faChartSimple": "histogram",
    "faCheck": "check-mark",
    "faCircleInfo": "info",
    "faClock": "stopwatch",
    "faCog": "cog",
    "faDroplet": "water-drop",
    "faFaucet": "tap",
    "faGauge": "speedometer",
    "faGaugeHigh": "speedometer",
    "faGears": "gears",
    "faHome": "house",
    "faList": "scroll-unfurled",
    "faLock": "padlock",
    "faMagnifyingGlassChart": "magnifying-glass",
    "faMobileScreen": "smartphone",
    "faMortarPestle": "coffee-beans",
    "faMugHot": "coffee-cup",
    "faPause": "pause-button",
    "faPlay": "play-button",
    "faPowerOff": "power-button",
    "faPuzzlePiece": "jigsaw-piece",
    "faRotate": "cycle",
    "faScaleBalanced": "kitchen-scale",
    "faSearch": "magnifying-glass",
    "faSliders": "settings-knobs",
    "faStopwatch": "stopwatch",
    "faTemperatureFull": "thermometer-hot",
    "faTemperatureHalf": "medical-thermometer",
    "faTimeline": "backward-time",
    "faTint": "water-drop",
    "faTrashCan": "trash-can",
    "faTriangleExclamation": "hazard-sign",
    "faWeightScale": "kitchen-scale",
    "faWind": "heat-haze",
}

RESVG = """
const {Resvg}=require('@resvg/resvg-js');let s='';process.stdin.on('data',d=>s+=d).on('end',()=>{
const o={};for(const[k,v]of Object.entries(JSON.parse(s)))
o[k]=new Resvg(v,{fitTo:{mode:'width',value:1024}}).render().asPng().toString('base64');
process.stdout.write(JSON.stringify(o))})
"""


def load(tools: Path, name: str):
    """(viewBox size, path data) of an icon."""
    if name.startswith("ph:"):
        base = name[3:]
        svg = (tools / f"node_modules/@phosphor-icons/core/assets/{base.rsplit('-', 1)[1]}/{base}.svg").read_text("utf-8")
        size = int(re.search(r'viewBox="0 0 (\d+)', svg)[1])
    else:
        data = json.loads((tools / "node_modules/@iconify-json/game-icons/icons.json").read_text("utf-8"))
        svg, size = data["icons"][name]["body"], data.get("width", 512)
    paths = re.findall(r'<path[^>]*? d="([^"]+)"', svg)
    if len(paths) != 1 or "transform" in svg:
        raise SystemExit(f"{name}: expected one plain path")
    return size, paths[0]


def rasterize(tools: Path, icons: dict):
    svgs = {n: f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {s} {s}"><path d="{d}"/></svg>' for n, (s, d) in icons.items()}
    r = subprocess.run(["node", "-e", RESVG], input=json.dumps(svgs), capture_output=True, text=True, check=True, cwd=tools)
    import base64
    return {n: Image.open(io.BytesIO(base64.b64decode(b))).getchannel("A") for n, b in json.loads(r.stdout).items()}


def stock(image: str):
    """Size, colour format and visible bounds of a stock EEZ image."""
    text = (STOCK / f"ui_image_{image}.c").read_text("utf-8")
    w, h = (int(re.search(rf"header\.{a} = (\d+)", text)[1]) for a in "wh")
    cf = re.search(r"header\.cf = (LV_IMG_CF_\w+)", text)[1]
    body = text
    if cf == "LV_IMG_CF_TRUE_COLOR_ALPHA":
        body = re.search(r"#if LV_COLOR_DEPTH == 16 && LV_COLOR_16_SWAP == 0(.*?)#endif", text, re.S)[1]
    elif cf != "LV_IMG_CF_ALPHA_8BIT":
        raise SystemExit(f"{image}: unsupported format {cf}")
    values = bytes(int(v, 16) for v in re.findall(r"\b0x([0-9a-fA-F]{1,2})\b", body))
    alpha = values[2::3] if cf == "LV_IMG_CF_TRUE_COLOR_ALPHA" else values
    if len(alpha) != w * h:
        raise SystemExit(f"{image}: expected {w * h} pixels, found {len(alpha)}")
    return w, h, cf, Image.frombytes("L", (w, h), alpha).point(lambda a: 255 if a > 24 else 0).getbbox()


def fit(mask: Image.Image, w: int, h: int, box):
    """Scale the icon's visible part to the larger side of the stock bounds, centred on them."""
    mask = mask.crop(mask.getbbox())
    side = max(box[2] - box[0], box[3] - box[1])
    scale = min(side / max(mask.size), w / mask.width, h / mask.height)
    size = [max(1, round(v * scale)) for v in mask.size]
    x = min(max(round((box[0] + box[2] - size[0]) / 2), 0), w - size[0])
    y = min(max(round((box[1] + box[3] - size[1]) / 2), 0), h - size[1])
    canvas = Image.new("L", (w, h))
    canvas.paste(mask.resize(size, Image.Resampling.LANCZOS), (x, y))
    return canvas


def write_display(masks: dict):
    note = "/* fionn-custom: generated by scripts/fionn_icons.py. Icons: game-icons.net (CC BY 3.0), Phosphor (MIT); see NOTICE.md */\n"
    src = [note, '#include "fionn_icons.h"\n\n#if FIONN_ICONS\n']
    decl, redirect = [], []
    for image, icon in DISPLAY.items():
        w, h, cf, box = stock(image)
        alpha = fit(masks[icon], w, h, box).tobytes()
        color = cf == "LV_IMG_CF_TRUE_COLOR_ALPHA"
        # RGB565 + alpha: white in both byte orders, the UI recolours it.
        data = b"".join(b"\xff\xff" + bytes([a]) for a in alpha) if color else alpha
        if color:
            src.append('#if LV_COLOR_DEPTH != 16\n#error "fionn_icons: RGB565 only"\n#endif\n')
        src.append(f"static const LV_ATTRIBUTE_LARGE_CONST uint8_t {image}_map[] = {{ // {icon}\n")
        src += ["    " + " ".join(f"0x{b:02x}," for b in data[i:i + 20]) + "\n" for i in range(0, len(data), 20)]
        src.append(
            f"}};\nconst lv_img_dsc_t fionn_img_{image} = {{\n    .header.cf = {cf},\n    .header.always_zero = 0,\n"
            f"    .header.reserved = 0,\n    .header.w = {w},\n    .header.h = {h},\n    .data_size = {len(data)},\n"
            f"    .data = {image}_map,\n}};\n\n"
        )
        decl.append(f"extern const lv_img_dsc_t fionn_img_{image};\n")
        redirect.append(f"#define img_{image} fionn_img_{image}\n")
    src.append("#endif\n")
    head = (
        note + "#ifndef FIONN_ICONS_H\n#define FIONN_ICONS_H\n\n#include <lvgl.h>\n\n// Set to 0 for the stock icons.\n"
        "#ifndef FIONN_ICONS\n#define FIONN_ICONS 1\n#endif\n\n#if FIONN_ICONS\n#ifdef __cplusplus\nextern \"C\" {\n#endif\n\n"
        + "".join(decl) + "\n#ifdef __cplusplus\n}\n#endif\n\n// Redirect the generated EEZ image symbols.\n" + "".join(redirect)
        + "#endif\n\n#endif\n"
    )
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "fionn_icons.c").write_text("".join(src), "utf-8", newline="\n")
    (OUT / "fionn_icons.h").write_text(head, "utf-8", newline="\n")


def write_web(icons: dict):
    lines = [
        "// fionn-custom: generated by scripts/fionn_icons.py. Icons: game-icons.net (CC BY 3.0), Phosphor (MIT);\n"
        "// see src/display/ui/fionn/icons/NOTICE.md. Format: Font Awesome icon definitions.\n/* prettier-ignore */\n"
        "export const FIONN_ICONS = {\n"
    ]
    for fa, name in WEBUI.items():
        size, path = icons[name]
        icon = {"prefix": "fas", "iconName": f"fionn-{name.replace('ph:', '')}", "icon": [size, size, [], "", path]}
        lines.append(f"  {fa}: {json.dumps(icon)},\n")
    WEB.write_text("".join(lines) + "};\n", "utf-8", newline="\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tools", default="C:/dev/_tools/icons")
    tools = Path(ap.parse_args().tools)
    icons = {n: load(tools, n) for n in sorted({*DISPLAY.values(), *WEBUI.values()})}
    write_display(rasterize(tools, {n: icons[n] for n in set(DISPLAY.values())}))
    write_web(icons)
    print(f"{len(DISPLAY)} display icons, {len(WEBUI)} WebUI icons")


if __name__ == "__main__":
    main()
