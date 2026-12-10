# AGENTS.md — Ferretería Alvear Bulon Fer

> Leer este archivo completo al iniciar la sesión. Es la fuente de verdad del proyecto.
> `CONTEXT.md` es documentación histórica para humanos: NO leerlo salvo que se pida. Si difieren, manda este archivo.
> Última actualización: 2026-12-09

## 1. Qué es

App de escritorio para gestionar caja y ventas de una ferretería. Python + CustomTkinter (GUI) + SQLite local.
Sin internet, sin servidores, instalación mínima. Código e interfaz en **español**.
Repo: https://github.com/ivanmalaniuk/Sistema-de-gesti-n-ferreter-a-AlvearBulonFer- (usuario GitHub: `ivanmalaniuk`).

## 2. Prioridades (en este orden)

1. **Confiabilidad**: nunca perder ni corromper datos de ventas/gastos.
2. **Rapidez**: la PC del local es lenta. Arranque y cada pestaña deben abrir rápido.
3. **Simplicidad**: el usuario final no sabe programar; la interfaz debe ser obvia.
4. Todo lo demás (estética, features extra) va después.

## 3. Entorno y uso real

- **PC del local**: Windows 11, hardware lento (poca potencia). Probar ahí, no solo en el equipo de desarrollo.
- **Desarrollo**: Fedora Linux, Python 3.14.x.
- **Entorno recomendado**: Python 3.12/3.13 con PySide6 6.12.
- **Usuario final**: el encargado del negocio, un solo usuario, un solo equipo, uso diario (ventas al mostrador, gastos, listas de precios del proveedor, reportes mensuales).
- **Empaquetado a Windows** (cuando toque): PyInstaller en modo `--onedir`, NO `--onefile` (onefile se descomprime en cada arranque y es lento en PC vieja).
- La app es PySide6: `python main.py` abre la ventana. La interfaz Tkinter/CustomTkinter se eliminó (issue #35).

## 4. Reglas de trabajo para el agente

**Anti-sobreingeniería (importante)**
- Hacer lo mínimo que resuelve la tarea. Sin capas, patrones, clases base ni abstracciones nuevas.
- No agregar dependencias sin preguntar. No usar pandas ni librerías pesadas.
- No refactorizar código que no está en la tarea. No reformatear archivos enteros.
- Si hay dos soluciones, elegir la más simple y más liviana, y decir en una línea por qué.


**Ahorro de tokens**
- Leer solo los archivos necesarios para la tarea; usar búsqueda (grep) antes de abrir archivos grandes.
- No releer lo que ya se leyó en la sesión. No pegar archivos completos en las respuestas; mostrar solo el diff o la parte cambiada.
- Respuestas cortas: qué se hizo, qué archivos, cómo probarlo.
- Usar el orquestador/subagentes solo para features que tocan varias capas a la vez.
- Modo plan solo para tareas grandes; para bugs y cambios chicos ir directo.
- Explicaciones sensillas

**Skills**
- Hay skills descargadas en este equipo porque se usan en OTROS proyectos. **No son necesariamente útiles acá.** La unica que si se utilizara es caveman (npx skills add https://github.com/juliusbrussee/caveman --skill caveman)
- No listarlas, no leerlas y no invocarlas por defecto. Usar una solo si la tarea la requiere claramente o si el usuario lo pide.

**Código**
- Responder y comentar en español. Nombres de dominio ya existentes en inglés (Product, Sale…) se mantienen.
- Capas: `domain → application → infrastructure → presentation`. La UI nunca ejecuta SQL; los servicios dependen de las interfaces de `domain`.
- Listas largas: `ttk.Treeview` + SQL con `LIMIT`; nunca un widget por fila.
- Operaciones que tocan varias tablas (ej. venta + ítems): una sola transacción.
- Cada cambio de lógica de negocio lleva su test en `tests/`. Correr `python -m pytest tests/ -q` antes de cerrar la tarea.
- No tocar `ferreteria.db`, backups ni listas de precios reales.

## 5. Arquitectura (resumen)

```
main.py                      # ensambla dependencias
src/domain/                  # entities.py (Product, SaleItem, Sale, Expense), interfaces.py (IProductRepo, ISaleRepo, IExpenseRepo, ISettingsRepo)
src/application/             # product_, sale_, expense_, report_, list_, settings_service.py
src/infrastructure/          # database.py + un repositorio SQLite por entidad
src/presentation/            # qt_app.py (arranque), qt_main_window.py (barra lateral), qt_*_view.py (una por pantalla), qt_settings_dialog.py, qt_theme.py/.qss, pdf_boleta.py
src/presentation/recursos/   # iconos SVG del tema PySide6
tests/                       # un test por servicio y por pantalla Qt (111 tests pasando a la fecha)
```

Pestañas: Registrar Venta, Registrar Gasto, Productos, Reportes, Cargar Lista, Configuración (⚙). Hay además vistas de Crear Boleta, Faltantes, historial de ventas y comparar mercados.

## 6. Datos

SQLite (WAL, foreign keys ON). Se crea sola en la raíz al primer arranque.

- `products`: id, name, category, supplier, list_date, supplier_price, selling_price, unit_quantity (1 = unitario), unit_price, price_usd, selling_price_usd (legacy, sin uso en UI), margin_pct (default 60), created_at
- `sales`: id, total_amount, created_at
- `sale_items`: id, sale_id→sales, product_id→products, quantity (en unidades), unit_price (al momento de la venta), subtotal
- `expenses`: id, description, amount, date, category (Insumos, Servicios, Alquiler…), created_at
- `settings`: key, value → `usd_rate`/`profit_margin` (legacy, sin uso en UI), `backup_dir` (default `backups`), `backup_keep` (default 10)

Dinero: centavos enteros (`INTEGER`) en SQLite desde issue #8; `Decimal` en pesos solo en el dominio, conversión en el límite repositorio (`src/infrastructure/cents.py`). Las bases viejas con `REAL` se migran solas al arrancar, con backup previo.

**Fórmulas de precio** (al importar y al recalcular):
```
selling_price = supplier_price * (1 + margin_pct/100)   # margin_pct 60 = +60%
unit_price    = selling_price / unit_quantity
```
`price_usd`/`selling_price_usd` quedan en 0 (legacy, no se usan).

**Importación de listas**
- Formato simple (XLSX): col0 nombre, col1 categoría, col2 precio proveedor; con o sin encabezado.
- Formato FGP mayorista (XLS viejo): header detectado buscando "Codigo" en col 0; se saltean ~20 filas iniciales; columnas: Codigo, Detalle (categoría), Descripcion, Precio lista, IVA %, **Precio con IVA**. **Se toma col 5 (con IVA), NO col 3.** Nombre = `"{Detalle} - {Descripcion}"`. Si no se detecta FGP, se usa el formato simple.

## 7. Problemas conocidos y soluciones

| Problema | Causa | Estado / solución |
|---|---|---|
| Crash al iniciar (`bgerror ... invalid command name`) | `tkinterdnd2` incompatible con Tk 9.0 como clase base de `App` | Resuelto: `app.py` fuerza `ctk.CTk`. Drag & drop de archivos deshabilitado |
| Rueda del ratón no scrolleaba | Handler de `CTkScrollableFrame` falla con Tk 9.0 | Resuelto: migración completa a `ttk.Treeview`; `wheel_scroll.py` eliminado (issue #23) |
| Crash/lentitud en vista previa de listas | Cientos de `CTkLabel` | Resuelto: un solo label con resumen de texto |
| Lentitud general en PC del local | CustomTkinter dibuja cada widget en Canvas; tablas con widgets por fila; versiones nuevas de Python/Tk | Resuelto en listas: todas las vistas usan `ttk.Treeview` + `LIMIT`/debounce donde aplica (issues #5, #22, #23) |
| Sin respaldo de datos | No implementado | Resuelto (2026-11-13): backup automático al cerrar, API de sqlite3, carpeta/N configurables (issue #2) |
| Aviso de entorno | Sin documentar ni avisar el desajuste Python/Tk | Resuelto (2026-11-19): `environment.py` avisa al arrancar si Python/Tk no son 3.12/3.13 + 8.6 (issue #3) |
| Sin empaquetado para Windows | No había spec ni documentación de build | Resuelto (2026-11-22): spec `--onedir` + `BUILD.md`; base y backups junto al `.exe` (issue #9) |
| Migración a centavos aborta al arrancar | 11 `sale_items` con producto borrado (FK rota previa); el check no distinguía su origen | Resuelto (2026-11-22): solo aborta si la migración agrega una violación nueva; conserva las viejas (issue #18) |

## 8. Backlog priorizado (crear un issue por ítem, en este orden)

1. ~~Backup automático al cerrar la app (API de backup de sqlite3, copia a otra carpeta/USB, conservar las últimas N).~~ Hecho (issue #2).
2. ~~Fijar versiones estables (Python 3.12/3.13, Tk 8.6 si aplica) y documentarlas en `requirements.txt`.~~ Hecho (issue #3).
3. ~~Medir tiempo de arranque y de apertura de cada pestaña y registrar resultados aquí.~~ Hecho (issue #4): `python scripts/medir_rendimiento.py [--salida archivo.md]`.

   **Resultados — 2026-11-19, máquina de desarrollo** (Fedora, Python 3.14.10, Tk 9.0, CustomTkinter 6.0.0, 30.303 productos, carga 3,05, 717 MB de memoria disponible):

   | Fase de arranque | ms |
   |---|---:|
   | Importación (customtkinter, PIL, src) | 184 |
   | Construcción (DB + servicios + ventana) | 103.809 |
   | Primer dibujo en pantalla | 93.414 |
   | **Total arranque** | **197.407** |

   | Pestaña | Tipo | 1ª apertura (ms) | Repetida mín (ms) |
   |---|---|---:|---:|
   | Registrar Venta | inicial | 0,2 | 0,1 |
   | Productos | inicial | 799 | 119 |
   | Reportes | inicial | 115 | 220 |
   | Historial Ventas | inicial | 394 | 113 |
   | Registrar Gasto | demanda | 313 | 294 |
   | Cargar Lista | demanda | 1.456 | 117 |
   | Crear Boleta | demanda | 602 | 123 |
   | Comparar Mercados | demanda | 795 | 117 |
   | Faltantes | demanda | 515 | 130 |

   - Tres corridas el mismo día dieron 18,2 s / 136,8 s / 197,4 s de arranque: la máquina estaba con poca memoria libre (995 → 717 MB, ~3 GB de swap). Los números son **indicativos**, no una línea de base limpia.
   - Perfil (cProfile, misma máquina): ~92 % del tiempo de construcción se concentró en `SalesHistoryView` → `CTkScrollableFrame`/scrollbar. Apoya el ítem 4.
   - **Pendiente**: repetir la medición en la PC del local (Windows 11) con la app cerrada y la máquina en reposo.
4. ~~Reemplazar listas de widgets por `ttk.Treeview` (productos, ítems de venta, historial); búsqueda con SQL + `LIMIT` y *debounce*.~~ Hecho (issue #5, 2026-11-20). Vistas restantes migradas y `wheel_scroll.py` borrado (issues #22, #23).
5. ~~Índices en `products.name`, `sales.created_at`, `sale_items.sale_id`, `expenses.date`; `PRAGMA synchronous=NORMAL` con WAL; ventas en una transacción.~~ Hecho (issue #6, 2026-11-20).
6. ~~Importación de listas: imports perezosos (`openpyxl`/`xlrd` solo al abrir la pestaña), procesar en hilo con progreso.~~ Hecho (issue #7, 2026-11-20).
7. ~~Dinero en centavos enteros (migración de datos incluida y probada con copia de la base).~~ Hecho (issue #8).
8. ~~Empaquetado PyInstaller `--onedir` para Windows 11.~~ Hecho (issue #9, 2026-11-22).

Ideas futuras (NO hacer sin pedido): exportar reportes a PDF/Excel, gráficos mensuales, historial de listas por proveedor, control de stock.

## 9. Flujo Git / GitHub (usar `gh`)

- Un issue = una rama = un PR chico. Nunca push directo a `main`.
- Flujo: `gh issue create` → `git switch -c tipo/N-slug` (tipo: feat, fix, chore, docs) → commits convencionales (`feat:`, `fix:`, `chore:`, `docs:`) → `gh pr create` con `Closes #N` en el cuerpo.
- Antes del PR: tests en verde. Descripción del PR de 3–5 líneas: qué cambia, cómo probarlo.
- **No hacer merge sin confirmación del usuario.** Después del merge, volver a `main` y actualizar.
- Nunca commitear: `*.db`, `*.db-wal`, `*.db-shm`, backups, listas de precios (`.xls`/`.xlsx`), `.venv`, `__pycache__`. Verificar `.gitignore` antes del primer commit de cada sesión.
- Labels mínimos: `bug`, `feat`, `chore`, `docs`.

## 10. Mantenimiento de este archivo (el agente lo actualiza)

Al terminar cada tarea (antes de abrir el PR), actualizar este archivo en el mismo commit con prefijo `docs:`:
- §7: agregar problemas nuevos o marcar los resueltos.
- §8: tachar lo hecho y ajustar el orden si cambió algo.
- §3, §5, §6: reflejar cambios reales de entorno, estructura o esquema de datos.
- §11: agregar UNA línea de changelog (fecha, qué, issue/PR).
- Actualizar la fecha de "Última actualización".

Límites:
- Cambios mínimos y puntuales (editar la línea afectada, no reescribir secciones).
- **No modificar §2, §4 ni §9** sin aprobación explícita del usuario; si cree que hay que cambiarlas, proponerlo en la respuesta.
- Mantener el archivo por debajo de ~250 líneas: al superar §11 las 15 entradas, mover las más viejas a `CHANGELOG.md`.
- Solo registrar hechos verificados (tests corridos, cambios hechos), nunca suposiciones.

## 11. Changelog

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
- 2026-12-07 — Plan de migración a PySide6: tag `v1-tkinter`, rama larga `migracion-pyside6`, reglas de PR y criterio de mezcla (§13): 74 tests.
- 2026-12-07 — Base PySide6 (issue #27): ventana con barra lateral colapsable, tema QSS centralizado, carga de pantallas por etapas y `python main.py --qt`: 75 tests.
- 2026-12-07 — Pantalla Registrar Venta en PySide6 (issue #28): búsqueda con autocompletado, `QTableView` de ítems y atajos Ctrl+F / Ctrl+Enter / F2: 79 tests.
- 2026-12-07 — Pantalla Productos en PySide6 (issue #29): tabla con búsqueda SQL + `LIMIT` y debounce, alta/edición/borrado vía `ProductService`: 83 tests.
- 2026-12-07 — Pantalla Registrar Gasto en PySide6 (issue #30): formulario con validación y guardado vía `ExpenseService`: 86 tests.
- 2026-12-07 — Pantalla Reportes en PySide6 (issue #31): selector mes/año, cuatro tarjetas y tabla con los indicadores vía `ReportService`: 89 tests.
- 2026-12-07 — Pantalla Faltantes en PySide6 (issue #32): tabla con alta manual, alta desde catálogo y baja vía `MissingItemService`: 93 tests.
- 2026-12-07 — Pantalla Cargar Lista de Precios en PySide6 (issue #33): lectura XLSX/FGP e importación en hilo con progreso vía `ListService`, imports perezosos de openpyxl/xlrd: 99 tests.
- 2026-12-07 — Pantallas Historial de ventas, Crear Boleta y Comparar mercados en PySide6 (issue #34): `QTableView`, búsqueda SQL, detalle de items y eliminación vía `SaleService`; exportación de boleta a PDF; orden y filtro por proveedor vía `ProductService`: 111 tests.
- 2026-12-08 — Diálogo de Configuración en PySide6 y eliminación de Tkinter/CustomTkinter (issue #35): `main.py` abre solo PySide6, `requirements.txt` y `Ferreteria.spec` sin Tk, `scripts/medir_rendimiento.py` portado a Qt: 111 tests.
- 2026-12-08 — Empaquetado PyInstaller `--onedir` para PySide6 (issue #36): `qt_theme.qss` incluido en `datas`, base y backups junto al `.exe`, `BUILD.md` con pasos y checklist: 114 tests.
- 2026-12-08 — Docs §13: reglas nuevas UI Qt (sidebar/contraste/logos/margen por lista) y issues ajustados/creados (#29,#32-#34,#47-#51).
- 2026-12-08 — Sidebar Qt desplaza contenido con delay hover/leave; tokens contraste tema y pulido visual básico en venta (issue #47): 117 tests.
- 2026-12-08 — Cabecera común con 4 logos cacheados en pantallas Qt (issue #48): 119 tests.
- 2026-12-08 — Registrar Venta Qt: buscador tabla (proveedor/precios/fecha), debounce 150 ms, alerta roja >61 días y helper columnas (issue #49): 122 tests.
- 2026-12-09 — USD/margen global quitados de UI; margen % por lista (default 60) y `margin_pct` por producto (migración no destructiva, probada en copia temp DB) (issue #51): 121 tests.
- 2026-12-09 — Historial de ventas con gráfico semanal lun-sáb (barras ingreso bruto + ganancia, domingo como texto), navegación de semana y regla columna Producto en el detalle (issue #50): 127 tests.
- 2026-12-09 — Escala visual +15% (fuente base y QSS), títulos de pantalla y logos más grandes (`logo.jpeg` primero y 25% más alto), encabezados de tablas en MAYÚSCULA, grises con más contraste en ambos temas y gráfico del Historial a ~40% del alto (issue #58): 131 tests.

## 12. Tareas en curso — cierre en Linux (2026-11-22)

- [x] TL1 Casa local: volver a `main`, actualizar y limpiar ramas ya mergeadas.
- [x] TL2 Verificar en Linux el arranque de la app con la base real (crea backup antes de migrar).
- [x] TL3 Issue #22 + PR #24: migrar 3 vistas simples a `ttk.Treeview`.
- [x] TL3b Issue #23: migrar `crear_boleta_view.py` y borrar `wheel_scroll.py` (commit `1a603ec`, rama `chore/23-boleta-wheel`). Tests en verde, sin usos de `CTkScrollableFrame`/`wheel_scroll`.
- [x] TL4 Issue + rama + PR: test de que una FK nueva siga abortando la migración a centavos.
- [ ] TL5 Espejo Engram del documento ODD (bloqueado por identidad de proyecto).
- [ ] TL6 Decidir el destino de `.atl/` y `odd/` (hoy sin rastrear).
- [ ] TL7 PR de documentación con esta lista y los cambios en §7/§8/§11.

## 13. Migración PySide6 (rama larga `migracion-pyside6`)

Estado: completa en la rama. Las 9 pantallas y el diálogo de Configuración ya son PySide6; se eliminó Tkinter/CustomTkinter, `main.py` abre solo PySide6 y `requirements.txt` no tiene dependencias de Tk (issue #35). Falta el PR final a `main`.

**Volver atrás**
- `git switch main` deja la app Tkinter funcionando (la migración no se mezcla hasta el final).
- `git switch --detach v1-tkinter` da la versión exacta anterior a la migración (tag `v1-tkinter`).
- La rama `migracion-pyside6` se puede borrar sin afectar a `main`.

**Regla de PR (prevalece durante la migración)**
- Todos los PR apuntan a `migracion-pyside6`, nunca a `main`: `gh pr create --base migracion-pyside6`.
- Un issue = una rama `tipo/N-slug` desde `migracion-pyside6` = un PR chico.
- GitHub no cierra issues al mezclar en una rama no principal: cerrarlos a mano.

**Criterio para mezclar a main**
- Todas las pantallas migradas, `python -m pytest tests/ -q` en verde y prueba manual del usuario en la PC del local.
- Se hace con un único PR desde `migracion-pyside6` hacia `main`.

**Diseño (centralizado en un solo archivo de tema; sin colores sueltos en las vistas)**
- Barra lateral izquierda colapsable: angosta por defecto (solo íconos con tooltip), se expande al pasar el mouse con animación suave y DESPLAZA el contenido (no se superpone). La pestaña activa va resaltada en azul también en modo angosto.
- Orden: Registrar Venta, Productos, Faltantes, Reportes, Registrar Gasto, Historial de ventas, Cargar Lista, Crear Boleta, Comparar mercados.
- Oscuro por defecto, intercambiable a claro. Barra lateral oscura; contenido en gris muy claro con tarjetas blancas de esquinas redondeadas y sombra suave.
- Una sola tipografía, tamaños consistentes, buen espaciado. Paleta corta: azul principal, grises, verde éxito, rojo error.
- Botón principal grande y de color; búsqueda de producto grande, al frente y con autocompletado.
- Tablas con `QTableView` (filas alternadas, encabezados limpios); nunca un widget por fila.
- Atajos de teclado: buscar, agregar ítem, registrar venta.
- Íconos SVG simples de un set libre; revisar la licencia antes de agregar cualquier librería y avisar.

**Carga de pantallas**
- Solo Registrar Venta existe antes de mostrar la ventana.
- Con la ventana visible y sin bloquear la interfaz, se crean de a una (`QTimer.singleShot`): Productos, Reportes, Registrar Gasto y Faltantes.
- Historial de ventas, Cargar Lista, Crear Boleta y Comparar mercados se crean al entrar por primera vez a la pestaña.
- Toda pantalla creada se reutiliza; nunca se vuelve a crear. `openpyxl`/`xlrd` se importan solo al entrar a Cargar Lista.

**REGLAS NUEVAS (prevalecen sobre reglas anteriores de §13)**
- Tablas: la columna "Producto" ocupa ~50% del ancho; el resto se reparte (Cantidad angosta, luego precios, subtotal, etc.). El nombre completo debe leerse siempre: salto de línea o tooltip, nunca cortarlo sin alternativa. Un único helper compartido en `presentation` (reutilizado en 3+ pantallas). Aplica a Venta, Faltantes, Historial, Comparar mercados y futuras. Recalcular columnas al terminar de redimensionar/animar, no por frame.
- Colores en el archivo de tema, con tokens `texto_secundario` y `rojo_alerta`. Oscuro: gris más claro; claro: gris más oscuro. Contraste mínimo 4.5:1 verificado numéricamente (partida: oscuro #A9B4C6, claro #4B5563, rojo oscuro #F87171, rojo claro #DC2626). Aplica a encabezados, placeholders y etiquetas secundarias.
- Alerta de antigüedad (Registrar Venta): producto con `list_date` de más de 61 días (`hoy - list_date`, estrictamente mayor) se muestra en rojo en búsqueda e ítems agregados. `list_date` vacía/inválida: color normal.
- Barra lateral: DESPLAZA el contenido (no se superpone). Expande tras ~120 ms de hover y colapsa ~200 ms después de salir (evita parpadeo al cruzar íconos). Animación de ancho, sin recrear widgets.
- Cabecera común (un solo componente) en todas las pestañas: una fila con título a la izquierda y los 4 logos a la derecha (zonas 1:1). Logos (`otto.jpeg`, `noesys.jpeg`, `logo.jpeg`, `logoIvan.png`, en orden) a 56 px de alto, mismo alto, esquinas redondeadas y fondo claro; repartidos en la mitad derecha (primer logo en 50% del ancho, último en borde derecho) con hueco igual entre logos (mínimo 12 px; si no entran, escalan juntos). Alto cabecera = logo + 8 px arriba/abajo; ~12 px hasta el contenido. Carga única/cache QPixmap, rutas pathlib relativas, compatible PyInstaller. No modificar originales.
- Moneda: se elimina el tipo de cambio USD de la app. Margen ya no global: porcentaje por lista, 60 por defecto (`selling_price = supplier_price * (1 + margen/100)`, equivalente al 160 anterior).

