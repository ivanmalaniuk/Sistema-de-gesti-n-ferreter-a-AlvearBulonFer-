# Changelog (histórico)

Entradas movidas desde AGENTS.md para mantenerlo corto.

- 2026-07-23 — Versión inicial: arquitectura en capas, CRUD de productos, ventas, gastos, reportes, importación XLSX y FGP, 29 tests.
- 2026-08-01 — Fix: rueda del ratón vía `wheel_scroll.py`.
- 2026-11-13 — Creado AGENTS.md; definido backlog de rendimiento y confiabilidad.
- 2026-11-13 — Backup automático al cerrar la app (issue #2): `backup.py`, settings `backup_dir`/`backup_keep`, 39 tests.
- 2026-11-19 — Versiones fijadas en `requirements.txt` y aviso de entorno al arrancar (issue #3): Python 3.12/3.13 + Tk 8.6, 44 tests.
- 2026-11-19 — Script de medición de rendimiento (issue #4): `scripts/medir_rendimiento.py`, resultados en §8.3, 47 tests.
- 2026-11-20 — Listas de productos, ítems de venta e historial migradas a `ttk.Treeview` con `LIMIT` y debounce; `search_sales` nuevo (issue #5), 48 tests.
- 2026-11-20 — Índices de búsqueda, `synchronous=NORMAL` y venta atómica con rollback (issue #6): 51 tests.
- 2026-11-20 — Lectura e importación de listas en hilo con barra de progreso; test que fija los imports perezosos de `openpyxl`/`xlrd` (issue #7): 55 tests.
- 2026-11-21 — Dinero en centavos enteros (issue #8): esquema `INTEGER`, migración automática con backup previo, conversión en repositorios: 70 tests.
- 2026-11-22 — Empaquetado PyInstaller onedir (issue #9): spec con recursos y assets de CustomTkinter, base junto al ejecutable, BUILD.md: 72 tests.
- 2026-11-22 — Fix: migración a centavos conserva FK huérfanas preexistentes y solo aborta ante violaciones nuevas (issue #18): 73 tests.
- 2026-11-22 — Crear boleta migrada a `ttk.Treeview` y `wheel_scroll.py` eliminado (issue #23): 73 tests.
