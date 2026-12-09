"""Prueba estatica del empaquetado PyInstaller (issue #36).

No compila el .exe: verifica que el spec y las dependencias incluyan los
recursos, el tema y los iconos de PySide6, y que no queden restos de Tk.
"""

import os

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _leer(nombre):
    with open(os.path.join(RAIZ, nombre), encoding="utf-8") as fh:
        return fh.read()


def test_spec_incluye_recursos_tema_e_iconos():
    spec = _leer("Ferreteria.spec")
    assert "src/recursos" in spec
    assert "src/presentation/recursos" in spec
    assert "src/presentation/qt_theme.qss" in spec


def test_spec_y_requirements_sin_dependencias_de_tk():
    spec = _leer("Ferreteria.spec")
    requirements = _leer("requirements.txt")
    for dependencia in ("customtkinter", "tkinterdnd2"):
        assert dependencia not in spec
        assert dependencia not in requirements


def test_main_arranca_con_pyside6():
    main = _leer("main.py")
    assert "qt_app" in main
    assert "tkinter" not in main
