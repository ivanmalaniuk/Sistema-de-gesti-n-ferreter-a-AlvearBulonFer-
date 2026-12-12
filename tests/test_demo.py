"""Pruebas del script de datos de demo (sin tocar la base real)."""

import sqlite3
from datetime import date, timedelta

import pytest

import scripts.demo as demo


def test_guard_rechaza_demo_igual_a_real(tmp_path):
    ruta = tmp_path / "ferreteria_demo.db"
    ruta.write_bytes(b"x")
    with pytest.raises(SystemExit):
        demo._verificar_seguridad(ruta, ruta)


def test_crear_genera_ventas_y_productos_viejos(tmp_path, monkeypatch):
    real = tmp_path / "real" / "ferreteria.db"
    real.parent.mkdir()
    real.write_bytes(b"base real intacta")
    monkeypatch.setattr(demo, "_ruta_real", lambda: real)
    monkeypatch.setenv("FERRETERIA_DEMO_DIR", str(tmp_path / "demo"))

    demo.crear()

    db = tmp_path / "demo" / "ferreteria_demo.db"
    assert db.exists()
    assert real.read_bytes() == b"base real intacta"

    conn = sqlite3.connect(str(db))
    try:
        hoy = date.today()
        lunes = hoy - timedelta(days=hoy.weekday())
        for semanas in (2, 1):
            for offset in range(6):
                dia = lunes - timedelta(weeks=semanas) + timedelta(days=offset)
                ventas = conn.execute(
                    "SELECT COUNT(*) FROM sales WHERE substr(created_at, 1, 10) = ?",
                    (dia.isoformat(),),
                ).fetchone()[0]
                assert ventas >= 8, "sin ventas el %s" % dia

        limite = hoy - timedelta(days=61)
        viejos = conn.execute(
            "SELECT COUNT(*) FROM products WHERE list_date < ?",
            (limite.isoformat(),),
        ).fetchone()[0]
        assert viejos >= 6
    finally:
        conn.close()
