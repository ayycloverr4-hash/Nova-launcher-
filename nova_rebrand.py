#!/usr/bin/env python3
"""Turn a Zalith Launcher 2 checkout into Nova Launcher. Usage: nova_rebrand.py <checkout>"""
import re
import sys
from pathlib import Path

APPLICATION_ID = "io.github.novamc.launcher"
APP_NAME = "Nova Launcher"

# 108x108 adaptive-icon grid; everything stays inside the central 66dp safe circle.
LOGO_N = "M35,72V36H43L61,60V50H69V72H61L43,48V72Z"
LOGO_STAR = "M65,29L67.4,35.6L74,38L67.4,40.4L65,47L62.6,40.4L56,38L62.6,35.6Z"

JAVA = "ZalithLauncher/src/main/java/com/movtery/zalithlauncher/"
RES = "ZalithLauncher/src/main/res/"

THEME_ROLES = """primary onPrimary primaryContainer onPrimaryContainer inversePrimary
secondary onSecondary secondaryContainer onSecondaryContainer
tertiary onTertiary tertiaryContainer onTertiaryContainer
background onBackground surface onSurface surfaceVariant onSurfaceVariant surfaceTint
inverseSurface inverseOnSurface outline outlineVariant scrim
surfaceBright surfaceDim surfaceContainerLowest surfaceContainerLow surfaceContainer
surfaceContainerHigh surfaceContainerHighest""".split()

# Greyscale levels (0 = black, 255 = white), in THEME_ROLES order.
DARK_LEVELS = [255, 0, 48, 255, 0,  220, 0, 40, 255,  190, 0, 56, 255,
               0, 255, 0, 255, 30, 200, 255,  240, 16, 120, 55, 0,
               45, 0, 0, 12, 18, 26, 36]
LIGHT_LEVELS = [0, 255, 222, 0, 255,  35, 255, 232, 0,  65, 255, 214, 0,
                255, 0, 255, 0, 238, 55, 0,  20, 244, 115, 200, 0,
                255, 222, 255, 250, 244, 236, 228]


def color_scheme(name: str, builder: str, levels: list) -> str:
    if len(levels) != len(THEME_ROLES):
        raise ValueError(f"{name}: expected {len(THEME_ROLES)} levels, got {len(levels)}")
    rows = "".join(
        f"    {role} = Color(0xFF{v:02X}{v:02X}{v:02X}),\n"
        for role, v in zip(THEME_ROLES, levels)
    )
    return f"internal val {name} = {builder}(\n{rows})\n"


def theme_source() -> str:
    return (
        "package com.movtery.zalithlauncher.ui.theme\n\n"
        "import androidx.compose.material3.darkColorScheme\n"
        "import androidx.compose.material3.lightColorScheme\n"
        "import androidx.compose.ui.graphics.Color\n\n"
        + color_scheme("novaDark", "darkColorScheme", DARK_LEVELS) + "\n"
        + color_scheme("novaLight", "lightColorScheme", LIGHT_LEVELS)
    )


def vector(size_dp: int, paths: list, viewport: str = "108", offset: int = 0) -> str:
    body = "".join(
        f'        <path android:fillColor="{color}" android:pathData="{data}"/>\n'
        for color, data in paths
    )
    return (
        '<vector xmlns:android="http://schemas.android.com/apk/res/android"\n'
        f'    android:width="{size_dp}dp" android:height="{size_dp}dp"\n'
        f'    android:viewportWidth="{viewport}" android:viewportHeight="{viewport}">\n'
        f'    <group android:translateX="{offset}" android:translateY="{offset}">\n'
        f'{body}    </group>\n</vector>\n'
    )


def sub_once(root: Path, rel: str, pattern: str, replacement: str) -> None:
    path = root / rel
    text = path.read_text(encoding="utf-8")
    new, count = re.subn(pattern, lambda _: replacement, text, flags=re.S)
    if count != 1:
        sys.exit(f"Patch failed: {rel}: expected 1 match for {pattern!r}, found {count}")
    path.write_text(new, encoding="utf-8")


def rebrand(root: Path) -> None:
    props = "ZalithLauncher/gradle.properties"
    for key, value in (("launcher_name", "NovaLauncher"),
                       ("launcher_app_name", APP_NAME),
                       ("launcher_short_name", "Nova")):
        sub_once(root, props, rf"(?<![\w]){key}=[^\n]*", f"{key}={value}")

    gradle = "ZalithLauncher/build.gradle.kts"
    sub_once(root, gradle,
             r'applicationId = zalithPackageName\s+applicationIdSuffix = "\.v2"',
             f'applicationId = "{APPLICATION_ID}"')
    # Upstream's release keystore password is private, so sign with the bundled debug key.
    sub_once(root, gradle, r'signingConfig = signingConfigs\.getByName\("releaseBuild"\)',
             'signingConfig = signingConfigs.getByName("debugBuild")')

    (root / JAVA / "ui/theme/NovaTheme.kt").write_text(theme_source(), encoding="utf-8")
    sub_once(root, JAVA + "ui/theme/Theme.kt",
             r"val targetColorScheme = remember\(.*?(?=var currentDarkTheme)",
             "val targetColorScheme = if (darkTheme) novaDark else novaLight\n\n    ")
    sub_once(root, JAVA + "setting/LauncherSettings.kt",
             r'enumSetting\("launcherDarkMode", DarkMode\.FollowSystem\)',
             'enumSetting("launcherDarkMode", DarkMode.Enable)')

    # Upstream's updater would offer official Zalith APKs inside Nova.
    sub_once(root, JAVA + "viewmodel/LauncherUpgradeViewModel.kt",
             r"private suspend fun fetchRemoteData\(\): RemoteData\? \{",
             "private suspend fun fetchRemoteData(): RemoteData? {\n        return null")

    # Required by upstream's additional license terms.
    sub_once(root, JAVA + "ui/screens/main/MainScreen.kt",
             r"\) \{\n                    changeTasksExpandedState\(\)\n                \}\n",
             ") {\n                    changeTasksExpandedState()\n                }\n\n"
             "                Text(\n"
             "                    modifier = Modifier\n"
             "                        .align(Alignment.BottomCenter)\n"
             "                        .padding(bottom = 2.dp),\n"
             '                    text = "Unofficial Modified Version",\n'
             "                    style = MaterialTheme.typography.labelSmall\n"
             "                )\n")

    white = [("#FFFFFF", LOGO_N), ("#FFFFFF", LOGO_STAR)]
    (root / RES / "drawable/ic_launcher_foreground.xml").write_text(vector(108, white))
    (root / RES / "drawable/ic_launcher_monochrome.xml").write_text(vector(108, white))
    (root / RES / "drawable/img_launcher.png").unlink()
    tile = ("#000000", "M30,18H78A12,12 0,0 1,90 30V78A12,12 0,0 1,78 90"
                       "H30A12,12 0,0 1,18 78V30A12,12 0,0 1,30 18Z")
    (root / RES / "drawable/img_launcher.xml").write_text(
        vector(72, [tile] + white, viewport="72", offset=-18))
    sub_once(root, RES + "values/ic_launcher_background.xml", r"#FFE08F", "#000000")
    for themes in ("values/themes.xml", "values-night/themes.xml"):
        sub_once(root, RES + themes,
                 r'<item name="windowSplashScreenAnimationDuration">200</item>',
                 '<item name="windowSplashScreenAnimationDuration">200</item>\n'
                 '        <item name="windowSplashScreenBackground">#000000</item>')


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    rebrand(Path(sys.argv[1]))
    print("Nova rebrand applied.")
