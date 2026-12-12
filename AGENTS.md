# AGENTS.md — Ferretería Alvear Bulon Fer

> Leer este archivo completo al iniciar la sesión. Es la fuente de verdad del proyecto.
> `CONTEXT.md` es documentación histórica para humanos: NO leerlo salvo que se pida. Si difieren, manda este archivo.
> Última actualización: 2026-12-12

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
   | Comparar Proveedores | demanda | 795 | 117 |
   | Faltantes | demanda | 515 | 130 |

   - Tres corridas el mismo día dieron 18,2 s / 136,8 s / 197,4 s de arranque: la máquina estaba con poca memoria libre (995 → 717 MB, ~3 GB de swap). Los números son **indicativos**, no una línea de base limpia.
   - Perfil (cProfile, misma máquina): ~92 % del tiempo de construcción se concentró en `SalesHistoryView` → `CTkScrollableFrame`/scrollbar. Apoya el ítem 4.
   - **Pendiente**: repetir la medición en la PC del local (Windows 11) con la app cerrada y la máquina en reposo.
4. ~~Reemplazar listas de widgets por `ttk.Treeview` (productos, ítems de venta, historial); búsqueda con SQL + `LIMIT` y *debounce*.~~ Hecho (issue #5, 2026-11-20). Vistas restantes migradas y `wheel_scroll.py` borrado (issues #22, #23).
5. ~~Índices en `products.name`, `sales.created_at`, `sale_items.sale_id`, `expenses.date`; `PRAGMA synchronous=NORMAL` con WAL; ventas en una transacción.~~ Hecho (issue #6, 2026-11-20).
6. ~~Importación de listas: imports perezosos (`openpyxl`/`xlrd` solo al abrir la pestaña), procesar en hilo con progreso.~~ Hecho (issue #7, 2026-11-20).
7. ~~Dinero en centavos enteros (migración de datos incluida y probada con copia de la base).~~ Hecho (issue #8).
8. ~~Empaquetado PyInstaller `--onedir` para Windows 11.~~ Hecho (issue #9, 2026-11-22). Al empaquetar PySide6 usar `--icon src/recursos/ferreterialogo.ico` y `--add-data` para incluir `src/recursos`.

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

- 2026-07-23 a 2026-11-22 — Base Tkinter: capas, CRUD/ventas/gastos/reportes/importación, backup, fixes Tk 9.0, índices, imports perezosos, dinero en centavos, PyInstaller onedir (issues #2-#9,#18,#23). Detalle previo movido a `CHANGELOG.md`.
- 2026-12-07 — Migración PySide6: base + 9 pantallas + Configuración; salida de Tkinter/CustomTkinter; main solo PySide6 (issues #27-#36). 114 tests.
- 2026-12-08 — UI Qt: reglas §13, sidebar que desplaza, cabecera con 4 logos, buscador venta con alerta >61 días (issues #47-#49). 122 tests.
- 2026-12-09 — Margen por lista (default 60) y `margin_pct` por producto; sin USD/margen global en UI (issue #51). Historial con gráfico semanal (issue #50). 127 tests.
- 2026-12-10 — Ajustes UI: mínimos de columnas por encabezado, historial con scroll/gráfico -10%, cabecera con centro de `logo.jpeg` al 50%, Crear Boleta con buscador global+manual, ícono app y arranque maximizado (issue #60). 127 tests.
- 2026-12-10 — Cabecera: orden `logo.jpeg`, `otto.jpeg`, `noesys.jpeg`, `logoIvan.png`, logo centrado al 50% (±1 px), hueco igual y margen derecho garantizado (se achica el grupo si la ventana es angosta) (issue #64). 132 tests.
- 2026-12-10 — Cargar Lista: tabla de listas ya cargadas (proveedor, fecha de lista, archivo) con fila roja si la lista supera los 61 días y botón Eliminar Lista que borra lista + productos (conserva los ya vendidos) (issue #62). 131 tests.
- 2026-12-11 — Demo: `scripts/demo.py` con datos inventados en base aparte, `FERRETERIA_DB` y backup omitido en modo demo (issue #66). 133 tests.
- 2026-12-12 — Registrar Venta: botón "Quitar ítem" y tecla Supr (tabla enfocada) quitan la fila seleccionada, recalculan el total y pasan la selección a la vecina (issue #68). 135 tests.

## 12. Pendientes chicos

- [ ] TL5 Espejo Engram del documento ODD (bloqueado por identidad de proyecto).
- [ ] TL6 Decidir el destino de `.atl/` y `odd/` (hoy sin rastrear).

## 13. Migración PySide6 (rama larga `migracion-pyside6`)

Estado: completa en la rama. Las 9 pantallas y Configuración son PySide6; `main.py` abre solo PySide6 y `requirements.txt` no tiene Tk (issue #35). La app abre maximizada y usa ícono propio (`src/recursos/ferreterialogo.*`). Falta el PR final a `main`.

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
- Orden: Registrar Venta, Productos, Faltantes, Reportes, Registrar Gasto, Historial de ventas, Cargar Lista, Crear Boleta, Comparar Proveedores.
- Oscuro por defecto, intercambiable a claro. Barra lateral oscura; contenido en gris muy claro con tarjetas blancas de esquinas redondeadas y sombra suave.
- Una sola tipografía, tamaños consistentes, buen espaciado. Paleta corta: azul principal, grises, verde éxito, rojo error.
- Botón principal grande y de color; búsqueda de producto grande, al frente y con autocompletado.
- Tablas con `QTableView` (filas alternadas, encabezados limpios); nunca un widget por fila.
- Atajos de teclado: buscar, agregar ítem, registrar venta.
- Íconos SVG simples de un set libre; revisar la licencia antes de agregar cualquier librería y avisar.

**Carga de pantallas**
- Solo Registrar Venta existe antes de mostrar la ventana.
- Con la ventana visible y sin bloquear la interfaz, se crean de a una (`QTimer.singleShot`): Productos, Reportes, Registrar Gasto y Faltantes.
- Historial de ventas, Cargar Lista, Crear Boleta y Comparar Proveedores se crean al entrar por primera vez a la pestaña.
- Toda pantalla creada se reutiliza; nunca se vuelve a crear. `openpyxl`/`xlrd` se importan solo al entrar a Cargar Lista.

**REGLAS NUEVAS (prevalecen sobre reglas anteriores de §13)**
- Tablas: ninguna columna más angosta que su encabezado+padding (QFontMetrics). "Producto" es la más ancha (flex) en Venta/Faltantes/Historial/Productos; en Boleta cede Total; en Comparar Proveedores cede Fecha lista. Nombre completo siempre visible (tooltip). Helper compartido en `presentation`. Recalcular al redimensionar, no por frame.
- Colores en el archivo de tema, con tokens `texto_secundario` y `rojo_alerta`. Oscuro: gris más claro; claro: gris más oscuro. Contraste mínimo 4.5:1 verificado numéricamente (partida: oscuro #A9B4C6, claro #4B5563, rojo oscuro #F87171, rojo claro #DC2626). Aplica a encabezados, placeholders y etiquetas secundarias.
- Alerta de antigüedad (Registrar Venta): producto con `list_date` de más de 61 días (`hoy - list_date`, estrictamente mayor) se muestra en rojo en búsqueda e ítems agregados. `list_date` vacía/inválida: color normal.
- Barra lateral: DESPLAZA el contenido (no se superpone). Expande tras ~120 ms de hover y colapsa ~200 ms después de salir (evita parpadeo al cruzar íconos). Animación de ancho, sin recrear widgets.
- Cabecera común en todas las pestañas: título izq + 4 logos der (`logo.jpeg`, `otto.jpeg`, `noesys.jpeg`, `logoIvan.png`, orden fijo; no listar carpeta). Centro de `logo.jpeg` (±1 px) en el 50% del ancho del contenido; los otros 3 van a su derecha con hueco igual y margen derecho (nunca tocan el borde). 56 px alto, esquinas redondeadas, carga cacheada, rutas pathlib/PyInstaller. `ferreterialogo.*` es ícono de app, NO va en la cabecera. No modificar las imágenes originales.
- Moneda: se elimina el tipo de cambio USD de la app. Margen ya no global: porcentaje por lista, 60 por defecto (`selling_price = supplier_price * (1 + margen/100)`, equivalente al 160 anterior).


## 14. Demo para video

Datos 100% inventados en `demo/`: `python scripts/demo.py crear | ejecutar | verificar | limpiar`.
`ejecutar` define `FERRETERIA_DB` y en modo demo se omite el backup automático al cerrar.
Nunca toca la base real: solo calcula su SHA-256 como archivo de control.
`limpiar` borra `demo/` y deja todo como estaba; grabar el video entre `crear` y `limpiar`.
