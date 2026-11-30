# PyInstaller spec: onedir, windowed. Build with packaging/build.ps1.
from pathlib import Path

from PyInstaller.utils.hooks import copy_metadata

root = Path(SPECPATH).parent
assets = root / "src" / "duskit" / "assets"

# Only QtCore, QtGui, QtWidgets are used.
excludes = [
    "PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuickWidgets",
    "PySide6.QtPdf", "PySide6.QtSvg", "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets",
    "PySide6.QtDBus", "PySide6.QtConcurrent", "PySide6.QtTest", "PySide6.QtSql",
    "PySide6.QtXml", "PySide6.QtPrintSupport", "PySide6.QtDesigner", "PySide6.QtHelp",
    "PySide6.QtUiTools", "PySide6.QtQmlCore", "PySide6.QtQmlModels",
    "PySide6.QtQmlMeta", "PySide6.QtQmlWorkerScript", "PySide6.QtVirtualKeyboard",
    "tkinter", "unittest", "pydoc", "test",
]

# Qt files (path fragments under PySide6/) that the app never loads.
DROP = (
    "opengl32sw", "Qt6Qml", "Qt6Quick", "Qt6Network", "Qt6Pdf", "Qt6Svg",
    "Qt6OpenGL", "Qt6VirtualKeyboard", "Qt6Designer", "d3dcompiler", "Qt6DBus",
    "translations", "qtuiotouchplugin", "qt6qmlmodels",
    "imageformats/qpdf", "imageformats/qsvg", "imageformats/qtiff",
    "imageformats/qwebp", "imageformats/qicns", "imageformats/qtga",
    "imageformats/qwbmp", "imageformats/qgif", "imageformats/qjpeg",
    "plugins/generic/", "plugins/networkinformation/", "plugins/tls/",
    "plugins/iconengines/",
    "plugins/platforminputcontexts/", "plugins/qmltooling/",
)


def keep(entry):
    dest = entry[0].lower().replace("\\", "/")
    if not dest.startswith("pyside6/"):
        return True
    return not any(d.lower() in dest for d in DROP)


a = Analysis(
    [str(root / "src" / "duskit" / "__main__.py")],
    pathex=[str(root / "src")],
    datas=[(str(assets / "duskit.ico"), "duskit/assets")] + copy_metadata("duskit"),
    excludes=excludes,
    noarchive=False,
)
a.binaries = [b for b in a.binaries if keep(b)]
a.datas = [d for d in a.datas if keep(d)]

pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="duskit",
    console=False,
    icon=str(assets / "duskit.ico"),
)
coll = COLLECT(exe, a.binaries, a.datas, name="duskit")
