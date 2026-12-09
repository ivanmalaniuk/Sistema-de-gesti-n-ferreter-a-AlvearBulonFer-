# Build de Ferretería en Windows (PyInstaller --onedir)

Genera `dist/Ferreteria/` con `Ferreteria.exe` y sus DLLs. Esa carpeta completa se
copia a la PC del local y la app corre sin instalar Python.

## Camino rápido

1. Compilar en **Windows 11** con **Python 3.12 o 3.13**.
2. Instalar las dependencias de la app y de build en la máquina de build:
   `python -m pip install -r requirements.txt -r requirements-build.txt`
3. Generar el bundle:
   `python -m PyInstaller Ferreteria.spec --noconfirm`
4. Probar: ejecutar `dist/Ferreteria/Ferreteria.exe`.
5. Copiar la carpeta `dist/Ferreteria` completa a la PC del local.

## Instalación en la PC del local

- Copiar **toda** la carpeta `dist/Ferreteria`, no solo el `.exe`.
- No usar `C:\Program Files`: la base y los backups se escriben junto al `.exe` y
  esa carpeta necesita permiso de escritura. Usar por ejemplo `C:\Ferreteria`.
- No hace falta instalar Python en la PC del local.
- Si ya hay datos, copiar `ferreteria.db` dentro de la carpeta del `.exe` para
  conservarlos. Los backups se crean en la subcarpeta configurada.

## Detalles

| Tema | Decisión |
|---|---|
| Modo | `--onedir` (spec `Ferreteria.spec`). **Nunca `--onefile`**: descomprime en cada arranque y es lento en la PC vieja. |
| Datos | El spec incluye `src/recursos`, los iconos de `src/presentation/recursos` y `qt_theme.qss`; PyInstaller agrega las DLLs y plugins de PySide6 con sus hooks. |
| Base y backups | Se crean junto al `.exe`: `database.py` usa `sys.frozen` para resolver la carpeta del ejecutable y los backups relativos se resuelven contra esa misma carpeta. |
| Imports perezosos | Declara `openpyxl`, `xlrd` y `fpdf`. |
| Consola | `console=True`: `main.py` imprime el traceback y espera Enter si falla al arrancar. |
| UPX | Desactivado (`upx=False`) por compatibilidad y velocidad. |

## Checklist

- [ ] Build hecho en Windows 11 con Python 3.12/3.13.
- [ ] `dist/Ferreteria/Ferreteria.exe` abre la app.
- [ ] La base `ferreteria.db` se crea junto al `.exe`.
- [ ] `src/recursos/boleta.pdf` y las imágenes están dentro del bundle.
- [ ] Los íconos SVG de la barra y el tema (claro/oscuro) se ven bien: `qt_theme.qss` quedó incluido.
- [ ] La carpeta completa se copió a la PC del local en una ruta con escritura.
