"""
Datos 100% inventados para grabar un video de demostracion.

La demo vive en demo/ y se usa con FERRETERIA_DB. La base real NUNCA se
abre ni se copia: solo se calcula su SHA-256 como archivo de control.

Uso:
    python scripts/demo.py crear
    python scripts/demo.py ejecutar
    python scripts/demo.py verificar
    python scripts/demo.py limpiar
"""

import hashlib
import os
import random
import shutil
import sqlite3
import subprocess
import sys
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

SEMILLA = 20261211
PRECIO = Decimal("0.01")
PROVEEDORES = ("Proveedor Demo A", "Proveedor Demo B", "Proveedor Demo C")

# (nombre, categoria, unit_quantity, precio proveedor inventado)
PRODUCTOS = (
    ("Martillo carpintero 20 oz", "Herramientas", 1, 18000),
    ("Destornillador Phillips 6x100", "Herramientas", 1, 6500),
    ("Destornillador plano 8x150", "Herramientas", 1, 7200),
    ("Pinza universal 7 pulgadas", "Herramientas", 1, 11500),
    ("Llave combinada 13 mm", "Herramientas", 1, 5800),
    ("Llave combinada 17 mm", "Herramientas", 1, 7600),
    ("Serrucho 20 pulgadas", "Herramientas", 1, 14500),
    ("Cinta metrica 5 m", "Herramientas", 1, 6900),
    ("Nivel burbuja 60 cm", "Herramientas", 1, 12800),
    ("Taladro percutor 650 W", "Herramientas", 1, 82000),
    ("Juego de brocas 10 piezas", "Herramientas", 1, 16800),
    ("Maza de goma 24 oz", "Herramientas", 1, 9800),
    ("Tornillo autoperforante 8x1 x100", "Fijaciones", 100, 9200),
    ("Tornillo hex bolt 1/4 x2 x50", "Fijaciones", 50, 7800),
    ("Tarugo plastico 8 mm x100", "Fijaciones", 100, 3500),
    ("Clavo acero 2 pulgadas x1000", "Fijaciones", 1000, 12500),
    ("Arandela plana 8 mm x200", "Fijaciones", 200, 2600),
    ("Tuerca hexagonal 8 mm x100", "Fijaciones", 100, 3100),
    ("Cable unipolar 1,5 mm x10 m", "Electricidad", 10, 8600),
    ("Cable unipolar 2,5 mm x10 m", "Electricidad", 10, 13200),
    ("Cinta aisladora 20 m", "Electricidad", 1, 1800),
    ("Tomacorriente doble 10 A", "Electricidad", 1, 4200),
    ("Llave de luz simple", "Electricidad", 1, 3600),
    ("Disyuntor 2x20 A", "Electricidad", 1, 18500),
    ("Lampara LED 9 W", "Electricidad", 1, 2800),
    ("Cano PVC 1/2 x3 m", "Plomeria", 1, 5200),
    ("Codo PVC 1/2", "Plomeria", 1, 900),
    ("Te PVC 1/2", "Plomeria", 1, 1100),
    ("Llave de paso 1/2", "Plomeria", 1, 6800),
    ("Cinta teflon 10 m", "Plomeria", 1, 750),
    ("Silicona sanitaria 280 ml", "Plomeria", 1, 3900),
    ("Sifon flexible 1 1/4", "Plomeria", 1, 5400),
    ("Latex interior blanco 4 L", "Pinturas", 1, 14500),
    ("Latex exterior blanco 4 L", "Pinturas", 1, 17800),
    ("Esmalte sintetico negro 1 L", "Pinturas", 1, 9600),
    ("Enduido interior 4 kg", "Pinturas", 1, 7200),
    ("Pincel 3 pulgadas", "Pinturas", 1, 2800),
    ("Rodillo antigota 22 cm", "Pinturas", 1, 5400),
    ("Aguarras 1 L", "Pinturas", 1, 3200),
    ("Candado 40 mm", "Ferreteria general", 1, 6900),
    ("Cadena galvanizada x metro", "Ferreteria general", 1, 4200),
    ("Bisagra 3 pulgadas", "Ferreteria general", 1, 2400),
    ("Cerradura frente 40 mm", "Ferreteria general", 1, 11800),
    ("Cinta de embalar 50 m", "Ferreteria general", 1, 1500),
    ("Pegamento sintetico 120 ml", "Ferreteria general", 1, 2900),
    ("Malla media sombra 2x5 m", "Ferreteria general", 1, 7800),
)

# Nombres repetidos a proposito en los 3 proveedores (Comparar Proveedores)
COMPARABLES = (
    ("Taladro inalambrico 12 V", "Herramientas", 69000),
    ("Amoladora angular 4 1/2", "Herramientas", 54000),
    ("Hidrolavadora 1200 W", "Herramientas", 78000),
    ("Caja de herramientas 16 pulgadas", "Herramientas", 32000),
    ("Juego de llaves combinadas 8 piezas", "Herramientas", 41000),
    ("Soldador electrico 60 W", "Electricidad", 22000),
    ("Bomba sumergible 1/2 HP", "Electricidad", 88000),
    ("Pistola de calor 1800 W", "Electricidad", 47000),
    ("Compresor portatil 6 L", "Herramientas", 96000),
    ("Generador nafta 2 kW", "Electricidad", 185000),
    ("Lijadora orbital 200 W", "Herramientas", 52000),
    ("Detector de metales", "Herramientas", 36000),
)

FALTANTES = (
    ("Tornillo autoperforante 6x3/4 x500", "Proveedor Demo A", "Pedido la semana pasada"),
    ("Llave tubo 10 mm", "Proveedor Demo B", "Sin stock hace un mes"),
    ("Cinta metrica 8 m", "Proveedor Demo A", ""),
    ("Protector termico 10 A", "Proveedor Demo C", "Consultar precio"),
    ("Mezclador de pintura", "Proveedor Demo B", ""),
    ("Bisagra oculta 35 mm", "Proveedor Demo C", "Para el mueble del cliente"),
    ("Sierra copa 2 pulgadas", "Proveedor Demo A", ""),
    ("Conector RJ45 x10", "Proveedor Demo B", ""),
    ("Guantes de trabajo talle L", "Proveedor Demo C", "Reponer para la vidriera"),
)

LISTA_DEMO = (
    ("Destornillador de precision 6 piezas", "Herramientas", 8400),
    ("Llave allen 8 piezas", "Herramientas", 6200),
    ("Martillo de goma 16 oz", "Herramientas", 7900),
    ("Escuadra metalica 12 pulgadas", "Herramientas", 4300),
    ("Tornillo madera 5x50 x200", "Fijaciones", 5400),
    ("Clavo galvanizado 1 pulgada x500", "Fijaciones", 3900),
    ("Remache pop 4x12 x100", "Fijaciones", 4600),
    ("Cable taller 2x1 mm x5 m", "Electricidad", 7100),
    ("Portalampara colgante", "Electricidad", 2300),
    ("Ficha macho 10 A", "Electricidad", 1700),
    ("Valvula esferica 3/4", "Plomeria", 5800),
    ("Adaptador PVC 1/2 a 3/4", "Plomeria", 1200),
    ("Grifería monocomando", "Plomeria", 26500),
    ("Barniz marino 1 L", "Pinturas", 11200),
    ("Diluyente sintetico 1 L", "Pinturas", 3600),
    ("Bandega antideslizante 25 cm", "Pinturas", 2900),
    ("Candado reforzado 50 mm", "Ferreteria general", 8300),
    ("Zuncho metalico x metro", "Ferreteria general", 1900),
    ("Silicona transparente 300 ml", "Ferreteria general", 3400),
    ("Lona plastica 2x3 m", "Ferreteria general", 5200),
)


def _demo_dir() -> Path:
    return Path(os.environ.get("FERRETERIA_DEMO_DIR") or (RAIZ / "demo"))


def _demo_db() -> Path:
    return _demo_dir() / "ferreteria_demo.db"


def _sha_file() -> Path:
    return _demo_dir() / "real_db.sha256"


def _xlsx_file() -> Path:
    return _demo_dir() / "lista_demo.xlsx"


def _ruta_real() -> Path:
    """Ruta de la base real, con la misma funcion que usa la app."""
    from src.infrastructure.database import ruta_base

    return Path(ruta_base())


def _sha256(ruta: Path) -> str:
    """SHA-256 del archivo, sin abrirlo como base de datos."""
    digest = hashlib.sha256()
    with open(ruta, "rb") as archivo:
        for bloque in iter(lambda: archivo.read(1024 * 1024), b""):
            digest.update(bloque)
    return digest.hexdigest()


def _verificar_seguridad(real: Path, demo: Path) -> None:
    """Aborta si la demo apunta a la base real o si la app real esta abierta."""
    if Path(real).resolve() == Path(demo).resolve():
        raise SystemExit(
            "ERROR: la base demo coincide con la base real. Operacion abortada."
        )
    wal = Path(str(real) + "-wal")
    if wal.exists() and wal.stat().st_size > 0:
        raise SystemExit(
            "La app real parece estar abierta (hay datos en %s).\n"
            "Cierre la app real y vuelva a intentar." % wal
        )


def _producto(servicio, nombre, categoria, proveedor, lista, supplier_price, unit_quantity):
    selling = (supplier_price * (Decimal("1") + Decimal("60") / Decimal("100"))).quantize(
        PRECIO, rounding=ROUND_HALF_UP
    )
    unit = (selling / Decimal(unit_quantity)).quantize(PRECIO, rounding=ROUND_HALF_UP)
    return servicio.create_product(
        nombre,
        categoria,
        proveedor,
        lista,
        supplier_price,
        selling,
        unit_quantity,
        unit,
        margin_pct=60,
    )


def _crear_productos(product_service, rng) -> list:
    hoy = date.today()
    creados = []
    for i, (nombre, categoria, unit_quantity, precio) in enumerate(PRODUCTOS):
        proveedor = PROVEEDORES[i % len(PROVEEDORES)]
        dias = rng.randint(62, 89) if i < 7 else rng.randint(0, 29)
        lista = hoy - timedelta(days=dias)
        creados.append(
            _producto(
                product_service,
                nombre,
                categoria,
                proveedor,
                lista,
                Decimal(str(precio)),
                unit_quantity,
            )
        )

    for nombre, categoria, precio in COMPARABLES:
        for proveedor in PROVEEDORES:
            variacion = Decimal(str(round(rng.uniform(-0.12, 0.15), 2)))
            supplier_price = (Decimal(str(precio)) * (Decimal("1") + variacion)).quantize(
                PRECIO
            )
            lista = hoy - timedelta(days=rng.randint(3, 25))
            creados.append(
                _producto(
                    product_service,
                    nombre,
                    categoria,
                    proveedor,
                    lista,
                    supplier_price,
                    1,
                )
            )
    return creados


def _momento_comercial(rng, dia: date, ahora: datetime):
    intervalos = [(8 * 60, 13 * 60), (16 * 60, 20 * 60)]
    if dia == ahora.date():
        limite = ahora.hour * 60 + ahora.minute
        intervalos = [(a, min(b, limite)) for a, b in intervalos]
        intervalos = [(a, b) for a, b in intervalos if b > a]
    if not intervalos:
        return None
    inicio, fin = rng.choices(intervalos, weights=[b - a for a, b in intervalos])[0]
    minuto = rng.randint(inicio, fin - 1)
    return datetime.combine(dia, datetime.min.time()) + timedelta(minutes=minuto)


def _items_para(productos, rng, objetivo):
    """Arma 1-5 items que ronden el objetivo de la venta."""
    k = min(rng.choice((1, 1, 2, 2, 3, 4, 5)), len(productos))
    cuota = objetivo / k
    baratos = [p for p in productos if float(p.unit_price) <= max(cuota * 1.2, 1)]
    if len(baratos) < k:
        baratos = sorted(productos, key=lambda p: float(p.unit_price))[: max(8, k)]
    items = []
    for producto in rng.sample(baratos, k):
        precio = float(producto.unit_price)
        tope = 300 if producto.unit_quantity > 1 else 20
        cantidad = int(round(cuota / precio)) if precio > 0 else 1
        items.append((producto.id, Decimal(max(1, min(tope, cantidad)))))
    return items


def _registrar_venta(sale_service, productos, rng, momento, objetivo):
    items = _items_para(productos, rng, objetivo)
    cliente = ""
    if rng.random() < 0.15:
        cliente = "Cliente Demo %d" % rng.randint(1, 5)

    venta = sale_service.record_sale(items, customer=cliente)
    # Unico SQL directo: fijar la fecha en el pasado, solo en la base demo.
    conn = sqlite3.connect(str(_demo_db()))
    try:
        conn.execute(
            "UPDATE sales SET created_at = ? WHERE id = ?",
            (momento.isoformat(), venta.id),
        )
        conn.commit()
    finally:
        conn.close()
    return venta


def _crear_ventas(sale_service, productos, rng) -> None:
    hoy = date.today()
    ahora = datetime.now()
    lunes_actual = hoy - timedelta(days=hoy.weekday())
    conteos = (9, 12, 15, 18, 21, 24)
    pesos_dia = (0.25, 0.4, 0.55, 0.7, 0.85, 1.0)

    for semanas_atras in (2, 1, 0):
        lunes = lunes_actual - timedelta(weeks=semanas_atras)
        objetivo_previa = 0.0
        for offset in range(6):  # lunes a sabado
            dia = lunes + timedelta(days=offset)
            if dia > hoy:
                continue
            cantidad = max(8, min(25, conteos[offset] + rng.randint(-1, 1)))
            if offset == 5:
                cantidad = max(cantidad, 24)

            objetivo = (300000 + 700000 * pesos_dia[offset]) * rng.uniform(0.85, 1.15)
            if offset > 0:
                objetivo = max(objetivo, objetivo_previa * 1.04)
            objetivo = max(300000, min(1000000, objetivo))
            objetivo_previa = objetivo
            faltante = objetivo
            for i in range(cantidad):
                momento = _momento_comercial(rng, dia, ahora)
                if momento is None:
                    continue
                cuota = faltante / (cantidad - i)
                cuota = max(1000.0, cuota * rng.uniform(0.85, 1.15))
                venta = _registrar_venta(sale_service, productos, rng, momento, cuota)
                faltante -= float(venta.total_amount)


def _crear_gastos(expense_service, rng) -> None:
    hoy = date.today()
    inicio = hoy - timedelta(days=hoy.weekday()) - timedelta(weeks=2)
    meses = sorted({(inicio.year, inicio.month), (hoy.year, hoy.month)})
    plantillas = (
        ("Alquiler del local", "Alquiler", 320000),
        ("Energia electrica", "Servicios", 95000),
        ("Agua e internet", "Servicios", 62000),
        ("Reposicion de insumos", "Insumos", 180000),
        ("Bolsas y packaging", "Insumos", 45000),
    )
    for anio, mes in meses:
        for descripcion, categoria, monto in plantillas:
            ultimo = 28
            if (anio, mes) == (hoy.year, hoy.month):
                ultimo = hoy.day
            dia = rng.randint(1, max(1, ultimo))
            fecha = datetime(anio, mes, dia, 10, 0)
            jitter = Decimal(str(round(rng.uniform(0.9, 1.1), 2)))
            expense_service.record_expense(
                descripcion,
                (Decimal(str(monto)) * jitter).quantize(PRECIO),
                fecha,
                categoria,
            )


def _crear_faltantes(missing_service) -> None:
    for nombre, proveedor, notas in FALTANTES:
        missing_service.add_item(nombre, proveedor, notas)


def _crear_xlsx() -> None:
    from openpyxl import Workbook

    libro = Workbook()
    hoja = libro.active
    hoja.title = "Lista demo"
    hoja.append(["Nombre", "Categoria", "Precio proveedor"])
    for nombre, categoria, precio in LISTA_DEMO:
        hoja.append([nombre, categoria, precio])
    libro.save(str(_xlsx_file()))


def crear() -> None:
    demo_dir = _demo_dir()
    demo_dir.mkdir(parents=True, exist_ok=True)
    real = _ruta_real()
    _verificar_seguridad(real, _demo_db())
    if not real.exists():
        raise SystemExit(
            "No existe la base real en %s. Abra la app una vez primero." % real
        )

    sha_file = _sha_file()
    if not sha_file.exists():
        sha_file.write_text(_sha256(real), encoding="utf-8")

    for sufijo in ("", "-wal", "-shm"):
        archivo = Path(str(_demo_db()) + sufijo)
        if archivo.exists():
            archivo.unlink()

    anterior = os.environ.get("FERRETERIA_DB")
    os.environ["FERRETERIA_DB"] = str(_demo_db())
    try:
        from main import _crear_servicios

        servicios = _crear_servicios()
        rng = random.Random(SEMILLA)
        productos = _crear_productos(servicios["product_service"], rng)
        _crear_ventas(servicios["sale_service"], productos, rng)
        _crear_gastos(servicios["expense_service"], rng)
        _crear_faltantes(servicios["missing_service"])
        _crear_xlsx()
    finally:
        if anterior is None:
            os.environ.pop("FERRETERIA_DB", None)
        else:
            os.environ["FERRETERIA_DB"] = anterior

    print("Datos demo creados en %s" % _demo_db())


def ejecutar() -> None:
    _verificar_seguridad(_ruta_real(), _demo_db())
    if not _demo_db().exists():
        crear()
    entorno = os.environ.copy()
    entorno["FERRETERIA_DB"] = str(_demo_db())
    print("MODO DEMO: base inventada")
    subprocess.run(
        [sys.executable, str(RAIZ / "main.py"), "--qt"],
        cwd=str(RAIZ),
        env=entorno,
        check=False,
    )


def verificar() -> bool:
    real = _ruta_real()
    sha_file = _sha_file()
    if not sha_file.exists():
        print("ALERTA: no hay hash guardado. Ejecute 'crear' primero.")
        return False
    if not real.exists():
        print("ALERTA: la base real ya no existe en %s" % real)
        return False
    if _sha256(real) == sha_file.read_text(encoding="utf-8").strip():
        print("OK: la base real no cambio.")
        return True
    print("ALERTA: la base real cambio desde que se creo la demo.")
    return False


def limpiar() -> None:
    verificar()
    demo_dir = _demo_dir()
    if demo_dir.exists():
        raiz = RAIZ.resolve()
        if demo_dir.resolve() == raiz or demo_dir.resolve() == _ruta_real().resolve().parent:
            raise SystemExit("ERROR: ruta demo insegura: %s" % demo_dir)
        shutil.rmtree(demo_dir)
    print("Todo volvio a la normalidad: se borro la demo.")


COMANDOS = {
    "crear": crear,
    "ejecutar": ejecutar,
    "verificar": verificar,
    "limpiar": limpiar,
}


def main(argv=None) -> None:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1 or argv[0] not in COMANDOS:
        print("Uso: python scripts/demo.py {crear|ejecutar|verificar|limpiar}")
        raise SystemExit(2)
    COMANDOS[argv[0]]()


if __name__ == "__main__":
    main()
