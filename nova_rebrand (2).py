#!/usr/bin/env python3
"""Turn a Zalith Launcher (1.x) checkout into Nova Launcher. Usage: nova_rebrand.py <checkout>"""
import re
import sys
from pathlib import Path

APPLICATION_ID = "io.github.novamc.launcher"
APP_NAME = "Nova Launcher"

# 108x108 adaptive-icon grid; everything stays inside the central safe circle.
LOGO_N = "M35,72V36H43L61,60V50H69V72H61L43,48V72Z"
LOGO_STAR = "M65,29L67.4,35.6L74,38L67.4,40.4L65,47L62.6,40.4L56,38L62.6,35.6Z"

MODULE = "ZalithLauncher/"
RES = MODULE + "src/main/res/"
JAVA = MODULE + "src/main/java/"

# Light theme: soft grey page, near-white cards, black text.
LIGHT = {
    "background_app": "#F1F1F1", "background_app_error": "#E9DEDE",
    "background_overlay": "#E2E2E2", "background_status_bar": "#F7F7F7",
    "background_menu_top": "#F8F8F8", "background_menu_top_error": "#E8D2D2",
    "background_menu_element": "#8C8C8C",
    "button_background": "#E6E6E6", "button_background_selected": "#CFCFCF",
    "dialog_background": "#F8F8F8",
    "menu_bar": "#E8E8E8", "menu_bar_text": "#0E0E0E", "menu_progress": "#151515",
    "background_item_selected": "#D8D0D0D0", "background_item_disabled": "#D9DCDCDC",
    "background_sponsor_intermediate": "#CCE0E0E0", "background_sponsor_advanced": "#CCCFCFCF",
    "edit_box_fill": "#E9E9E9", "edit_box_fill_selected": "#DADADA",
    "settings_category": "#2B2B2B",
}
# Dark theme: same idea inverted. menu_bar_text is new here (the light value is dark).
DARK = {
    "background_app": "#121212", "background_app_error": "#2A1D1D",
    "background_overlay": "#3A3A3A", "background_status_bar": "#1A1A1A",
    "background_menu_top": "#1A1A1A", "background_menu_element": "#8A8A8A",
    "button_background": "#2E2E2E", "button_background_selected": "#444444",
    "dialog_background": "#1E1E1E",
    "menu_bar": "#3A3A3A", "menu_bar_text": "#F2F2F2", "menu_overlay": "#BE1E1E1E",
    "menu_progress": "#E6E6E6",
    "background_item": "#BF262626", "background_item_selected": "#D8363636",
    "background_item_disabled": "#D83A2A2A",
    "background_sponsor_intermediate": "#80555555", "background_sponsor_advanced": "#80666666",
    "edit_box_fill": "#3A3A3A", "edit_box_fill_selected": "#505050",
    "settings_category": "#E0E0E0",
}


def sub_once(root: Path, rel: str, pattern: str, replacement: str) -> None:
    path = root / rel
    text = path.read_text(encoding="utf-8")
    new, count = re.subn(pattern, lambda _: replacement, text, flags=re.S)
    if count != 1:
        sys.exit(f"Patch failed: {rel}: expected 1 match for {pattern!r}, found {count}")
    path.write_text(new, encoding="utf-8")


def recolor(root: Path, rel: str, colors: dict) -> None:
    path = root / rel
    text = path.read_text(encoding="utf-8")
    for name, value in colors.items():
        pattern = rf'(<color name="{name}">)[^<]*(</color>)'
        if re.search(pattern, text):
            text = re.sub(pattern, lambda m: f"{m.group(1)}{value}{m.group(2)}", text)
        else:
            text = text.replace("</resources>", f'    <color name="{name}">{value}</color>\n</resources>')
    path.write_text(text, encoding="utf-8")


def parse_polygon(d: str) -> list:
    """Parse the M/L/H/V/Z subset of SVG path syntax used by the logo into points."""
    tokens = re.findall(r"[MLHVZ]|-?\d+\.?\d*", d)
    points, x, y, i = [], 0.0, 0.0, 0
    cmd = ""
    while i < len(tokens):
        if tokens[i] in "MLHVZ":
            cmd = tokens[i]
            i += 1
            if cmd == "Z":
                continue
        if cmd in "ML":
            x, y = float(tokens[i]), float(tokens[i + 1])
            i += 2
        elif cmd == "H":
            x = float(tokens[i]); i += 1
        elif cmd == "V":
            y = float(tokens[i]); i += 1
        points.append((x, y))
    return points


def draw_logo(size: int, mode: str):
    """mode: 'foreground' (white on transparent, 108 grid), 'square' or 'round' (legacy icon)."""
    from PIL import Image, ImageDraw
    ss = 4
    big = size * ss
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    if mode == "foreground":
        scale, offset = big / 108, 0
    else:
        scale, offset = big / 72, 18
        if mode == "round":
            draw.ellipse((0, 0, big - 1, big - 1), fill=(0, 0, 0, 255))
        else:
            draw.rounded_rectangle((0, 0, big - 1, big - 1), radius=big * 12 // 72, fill=(0, 0, 0, 255))
    for path in (LOGO_N, LOGO_STAR):
        pts = [((px - offset) * scale, (py - offset) * scale) for px, py in parse_polygon(path)]
        draw.polygon(pts, fill=(255, 255, 255, 255))
    return img.resize((size, size), Image.LANCZOS)


def write_icons(root: Path) -> None:
    densities = {"mdpi": 1, "hdpi": 1.5, "xhdpi": 2, "xxhdpi": 3, "xxxhdpi": 4}
    for name, factor in densities.items():
        folder = root / RES / f"mipmap-{name}"
        draw_logo(round(108 * factor), "foreground").save(folder / "ic_launcher_foreground.png")
        draw_logo(round(48 * factor), "square").save(folder / "ic_launcher.png")
        draw_logo(round(48 * factor), "round").save(folder / "ic_launcher_round.png")
    (root / RES / "drawable/ic_launcher_background.xml").write_text(
        '<shape xmlns:android="http://schemas.android.com/apk/res/android">\n'
        '    <solid android:color="#000000"/>\n</shape>\n', encoding="utf-8")


def rebrand(root: Path) -> None:
    props = MODULE + "gradle.properties"
    sub_once(root, props, r"(?m)^launcher_name=[^\n]*$", "launcher_name=NovaLauncher")
    sub_once(root, props, r"(?m)^launcher_app_name=[^\n]*$", f"launcher_app_name={APP_NAME}")

    gradle = MODULE + "build.gradle.kts"
    # Only the installed package id changes; the code namespace must stay as it is.
    sub_once(root, gradle, r"applicationId = nameId", f'applicationId = "{APPLICATION_ID}"')
    # Upstream's release keystore is private, so sign with the bundled debug key.
    sub_once(root, gradle, r'signingConfig = signingConfigs\.getByName\("releaseBuild"\)',
             'signingConfig = signingConfigs.getByName("customDebug")')

    recolor(root, RES + "values/colors.xml", LIGHT)
    recolor(root, RES + "values-night/colors_night.xml", DARK)
    # Start in light mode (the app still lets you switch to dark or system).
    sub_once(root, JAVA + "com/movtery/zalithlauncher/setting/AllSettings.kt",
             r'StringSettingUnit\("launcherTheme", "system"\)',
             'StringSettingUnit("launcherTheme", "light")')
    # The built-in updater would offer official Zalith APKs inside Nova.
    sub_once(root, JAVA + "com/movtery/zalithlauncher/feature/update/UpdateUtils.kt",
             r"val isRelease = \(ZHTools\.isRelease\(\) \|\| ZHTools\.isPreRelease\(\)\) && !ZHTools\.isDebug\(\)",
             "val isRelease = false")
    write_icons(root)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    rebrand(Path(sys.argv[1]))
    print("Nova rebrand applied.")
