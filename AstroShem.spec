import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all


root = Path(SPECPATH).resolve()
source = root / "src"
datas = [
    (str(source / "astroshem/shem/lenain.json"), "astroshem/shem"),
    (str(source / "astroshem/data/places.sqlite3"), "astroshem/data"),
]
binaries = []
hiddenimports = []
for package in ("kerykeion", "libephemeris", "tzdata"):
    package_data, package_binaries, package_imports = collect_all(package)
    datas.extend(package_data)
    binaries.extend(package_binaries)
    hiddenimports.extend(package_imports)

analysis = Analysis(
    [str(root / "scripts/run_astroshem.py")],
    pathex=[str(source)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
)
pyz = PYZ(analysis.pure)
exe = EXE(
    pyz,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="AstroShem",
    upx=False,
    console=sys.platform not in ("win32", "darwin"),
)
bundle = COLLECT(
    exe,
    analysis.binaries,
    analysis.datas,
    upx=False,
    name="AstroShem",
)
if sys.platform == "darwin":
    app = BUNDLE(bundle, name="AstroShem.app", bundle_identifier="com.astroshem.desktop")
