"""Gera o executável (um arquivo só) para o Linux.

Uso:  uv run --group build build.py   (instala tudo sozinho na primeira vez)
Saída: dist/teleprompter-flutuante
"""
from pathlib import Path

import PyInstaller.__main__

EXCLUDES = [
    # Módulos Qt pesados que o app não usa.
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
    "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuick3D", "PySide6.QtQuickWidgets",
    "PySide6.Qt3DCore", "PySide6.Qt3DRender", "PySide6.QtCharts", "PySide6.QtDataVisualization",
    "PySide6.QtGraphs", "PySide6.QtPdf", "PySide6.QtPdfWidgets", "PySide6.QtSql",
    "PySide6.QtBluetooth", "PySide6.QtPositioning", "PySide6.QtLocation",
    "PySide6.QtDesigner", "PySide6.QtHelp", "PySide6.QtTest", "PySide6.QtSvg",
    "PySide6.QtSpatialAudio", "PySide6.QtTextToSpeech", "PySide6.QtWebSockets",
    "PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets", "PySide6.QtNetwork",
    "tkinter", "unittest", "pydoc",
]

args = [
    "teleprompter_flutuante.py",
    "--name=teleprompter-flutuante",
    "--onefile",
    "--windowed",
    "--noconfirm",
    "--clean",
]
args += [f"--exclude-module={m}" for m in EXCLUDES]
PyInstaller.__main__.run(args)

saida = Path("dist") / "teleprompter-flutuante"
print(f"\nPronto: {saida.resolve()}  ({saida.stat().st_size / 1048576:.0f} MB)")
