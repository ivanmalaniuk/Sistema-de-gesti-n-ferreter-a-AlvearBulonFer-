import math
import customtkinter as ctk
from tkinter import filedialog, messagebox, ttk
from PIL import Image
from decimal import Decimal, InvalidOperation
from datetime import date, timedelta
import os

from src.application.product_service import ProductService
from src.presentation.pdf_boleta import generate_boleta_pdf

RESOURCES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "recursos")

# Columnas del resultado de busqueda: (id interno, titulo, ancho)
_SEARCH_COLUMNS = (
    ("name", "Producto", 320),
    ("price", "Precio", 120),
    ("supplier", "Proveedor", 150),
)

# Columnas de los items de la boleta: (id interno, titulo, ancho)
_ITEM_COLUMNS = (
    ("item", "Item", 50),
    ("name", "Producto", 320),
    ("qty", "Cantidad", 90),
    ("price", "P. Unitario", 110),
    ("total", "Total", 110),
)


class CrearBoletaView(ctk.CTkFrame):
    def __init__(self, master, product_service: ProductService):
        super().__init__(master)
        self._product_service = product_service
        self._items = []
        self._items_by_iid = {}  # iid del Treeview -> indice en self._items
        self._result_products = {}  # iid del Treeview -> Product
        self._selected_index = None
        self._build_ui()

    def _build_ui(self):
        # === HEADER: logo + titulo ===
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(10, 2))

        logo_path = os.path.join(RESOURCES, "logo.jpeg")
        if os.path.exists(logo_path):
            pil_img = Image.open(logo_path)
            pil_img.thumbnail((80, 80))
            self._logo_ctk = ctk.CTkImage(pil_img, size=pil_img.size)
            ctk.CTkLabel(header, image=self._logo_ctk, text="").pack(side="left", padx=(0, 10))

        title_frame = ctk.CTkFrame(header, fg_color="transparent")
        title_frame.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(
            title_frame, text="Ferretería Alvear Bulón Fer",
            font=("Arial", 22, "bold"),
        ).pack(anchor="w")
        ctk.CTkLabel(
            title_frame, text="Crear Boleta / Presupuesto",
            font=("Arial", 14),
            text_color="#555555",
        ).pack(anchor="w")

        # === CLIENTE + FECHA ===
        info_frame = ctk.CTkFrame(self, fg_color="transparent")
        info_frame.pack(fill="x", padx=20, pady=(5, 0))

        ctk.CTkLabel(info_frame, text="Cliente:", font=("Arial", 13, "bold")).pack(side="left", padx=(0, 5))
        self._client_entry = ctk.CTkEntry(info_frame, width=250)
        self._client_entry.pack(side="left", padx=5)

        ctk.CTkLabel(info_frame, text="Fecha:", font=("Arial", 13, "bold")).pack(side="left", padx=(20, 5))
        self._date_entry = ctk.CTkEntry(info_frame, width=130)
        self._date_entry.insert(0, date.today().isoformat())
        self._date_entry.pack(side="left", padx=5)

        # === SECCION DE BUSQUEDA ===
        search_frame = ctk.CTkFrame(self)
        search_frame.pack(fill="x", padx=20, pady=5)
        search_frame.grid_columnconfigure(5, weight=1)

        ctk.CTkLabel(search_frame, text="Agregar producto:").grid(
            row=0, column=0, padx=5, pady=5, sticky="w"
        )
        self._search_entry = ctk.CTkEntry(search_frame, width=350)
        self._search_entry.grid(row=0, column=1, padx=5, pady=5, sticky="w")
        self._search_entry.bind("<Return>", self._on_search)

        ctk.CTkLabel(search_frame, text="o manual:").grid(
            row=0, column=2, padx=(20, 2), pady=5
        )
        self._manual_entry = ctk.CTkEntry(search_frame, width=200)
        self._manual_entry.grid(row=0, column=3, padx=2, pady=5, sticky="w")
        self._manual_entry.bind("<Return>", lambda e: self._add_manual())

        self._add_manual_btn = ctk.CTkButton(
            search_frame, text="Agregar", width=80, command=self._add_manual,
        )
        self._add_manual_btn.grid(row=0, column=4, padx=5, pady=5)

        results_wrap = ctk.CTkFrame(search_frame)
        results_wrap.grid(row=1, column=0, columnspan=6, sticky="ew", pady=2, padx=5)

        self._search_results_tree = ttk.Treeview(
            results_wrap,
            columns=[c[0] for c in _SEARCH_COLUMNS],
            show="headings",
            selectmode="browse",
            height=5,
        )
        for col_id, title, width in _SEARCH_COLUMNS:
            self._search_results_tree.heading(col_id, text=title)
            self._search_results_tree.column(col_id, width=width, anchor="w", stretch=True)
        self._search_results_tree.tag_configure("old", foreground="#c62828")
        self._search_results_tree.bind("<<TreeviewSelect>>", self._on_result_select)

        results_scroll = ttk.Scrollbar(
            results_wrap, orient="vertical", command=self._search_results_tree.yview
        )
        self._search_results_tree.configure(yscrollcommand=results_scroll.set)
        self._search_results_tree.pack(side="left", fill="both", expand=True)
        results_scroll.pack(side="right", fill="y")

        self._search_info_label = ctk.CTkLabel(
            search_frame, text="", font=("Arial", 10, "italic"),
        )
        self._search_info_label.grid(row=2, column=0, columnspan=5, sticky="w", padx=5)

        self._add_result_btn = ctk.CTkButton(
            search_frame, text="Agregar seleccionado", state="disabled",
            command=self._add_selected_result, width=150, height=28,
            font=("Arial", 11), fg_color="#1565c0",
        )
        self._add_result_btn.grid(row=2, column=5, padx=5, pady=3, sticky="e")

        # === TABLA DE ITEMS ===
        table_frame = ctk.CTkFrame(self)
        table_frame.pack(fill="both", expand=True, padx=20, pady=2)

        # Formulario de edicion del item seleccionado
        edit_form = ctk.CTkFrame(table_frame)
        edit_form.pack(fill="x", pady=(2, 4))
        edit_form.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            edit_form, text="Editar item seleccionado:", font=("Arial", 12, "bold"),
        ).grid(row=0, column=0, columnspan=8, sticky="w", padx=5, pady=(3, 0))

        ctk.CTkLabel(edit_form, text="Producto:").grid(row=1, column=0, padx=5, pady=3, sticky="w")
        self._edit_name_entry = ctk.CTkEntry(edit_form, font=("Arial", 11))
        self._edit_name_entry.grid(row=1, column=1, padx=5, pady=3, sticky="ew")

        ctk.CTkLabel(edit_form, text="Cantidad:").grid(row=1, column=2, padx=5, pady=3, sticky="w")
        self._edit_qty_entry = ctk.CTkEntry(edit_form, width=80, font=("Arial", 11))
        self._edit_qty_entry.grid(row=1, column=3, padx=5, pady=3, sticky="w")

        ctk.CTkLabel(edit_form, text="P. Unitario:").grid(row=1, column=4, padx=5, pady=3, sticky="w")
        self._edit_price_entry = ctk.CTkEntry(edit_form, width=110, font=("Arial", 11))
        self._edit_price_entry.grid(row=1, column=5, padx=5, pady=3, sticky="w")

        self._apply_btn = ctk.CTkButton(
            edit_form, text="Aplicar cambios", state="disabled",
            command=self._apply_changes, width=130, height=28,
            font=("Arial", 11), fg_color="#1565c0",
        )
        self._apply_btn.grid(row=1, column=6, padx=5, pady=3)

        self._remove_btn = ctk.CTkButton(
            edit_form, text="Eliminar seleccionado", state="disabled",
            command=self._remove_selected, width=150, height=28,
            font=("Arial", 11), fg_color="#c62828",
        )
        self._remove_btn.grid(row=1, column=7, padx=5, pady=3)

        # Barra de acciones inferior: se empaqueta ANTES del Treeview expansible.
        bottom = ctk.CTkFrame(table_frame, fg_color="transparent")
        bottom.pack(side="bottom", fill="x", pady=(4, 2))

        self._total_label = ctk.CTkLabel(
            bottom, text="Total: $0.00", font=("Arial", 18, "bold"),
        )
        self._total_label.pack(side="left", padx=10)

        ctk.CTkButton(
            bottom, text="Limpiar Todo", fg_color="#757575",
            command=self._clear_all, width=120, height=35,
            font=("Arial", 13),
        ).pack(side="right", padx=8)

        self._export_btn = ctk.CTkButton(
            bottom, text="Exportar PDF", fg_color="#2e7d32",
            command=self._export_pdf, width=140, height=38,
            font=("Arial", 14, "bold"),
        )
        self._export_btn.pack(side="right", padx=8)
        self._export_btn.configure(state="disabled")

        tree_wrap = ctk.CTkFrame(table_frame)
        tree_wrap.pack(fill="both", expand=True, pady=2)

        self._items_tree = ttk.Treeview(
            tree_wrap,
            columns=[c[0] for c in _ITEM_COLUMNS],
            show="headings",
            selectmode="browse",
        )
        for col_id, title, width in _ITEM_COLUMNS:
            self._items_tree.heading(col_id, text=title)
            self._items_tree.column(col_id, width=width, anchor="w", stretch=True)
        self._items_tree.bind("<<TreeviewSelect>>", self._on_item_select)

        items_scroll = ttk.Scrollbar(
            tree_wrap, orient="vertical", command=self._items_tree.yview
        )
        self._items_tree.configure(yscrollcommand=items_scroll.set)
        self._items_tree.pack(side="left", fill="both", expand=True)
        items_scroll.pack(side="right", fill="y")

        # === FOOTER (estatico para referencia) ===
        footer_frame = ctk.CTkFrame(self, fg_color="#f5f5f5", height=50)
        footer_frame.pack(fill="x", padx=20, pady=5)
        footer_frame.pack_propagate(False)

        footer_text = ctk.CTkFrame(footer_frame, fg_color="transparent")
        footer_text.pack(side="left", padx=10, fill="y", expand=True)
        ctk.CTkLabel(footer_text, text="Ingeniero Lange 491", font=("Arial", 10)).pack(anchor="w")
        ctk.CTkLabel(footer_text, text="Alvear Bulon Fer", font=("Arial", 10)).pack(anchor="w")
        ctk.CTkLabel(footer_text, text="", font=("Arial", 4)).pack(anchor="w")
        ctk.CTkLabel(footer_text, text="Otto Impresiones", font=("Arial", 10)).pack(anchor="w")

        otto_path = os.path.join(RESOURCES, "otto.jpeg")
        if os.path.exists(otto_path):
            pil_otto = Image.open(otto_path)
            pil_otto.thumbnail((40, 50))
            self._otto_ctk = ctk.CTkImage(pil_otto, size=pil_otto.size)
            ctk.CTkLabel(footer_frame, image=self._otto_ctk, text="").pack(side="right", padx=10)

        self._render_items()

    # ---- Busqueda ----

    def _on_search(self, event=None):
        query = self._search_entry.get().strip()
        self._clear_results()
        if not query:
            return
        self._do_search(query)

    def _clear_results(self):
        for iid in self._search_results_tree.get_children():
            self._search_results_tree.delete(iid)
        self._result_products.clear()
        self._search_info_label.configure(text="")
        self._add_result_btn.configure(state="disabled")

    def _do_search(self, query):
        current = self._search_entry.get().strip()
        if current != query:
            return
        matches = self._product_service.search_products(query)
        if not matches:
            self._search_info_label.configure(text="Sin resultados")
            self._search_entry.focus_set()
            return
        cutoff = date.today() - timedelta(days=61)
        for product in matches[:15]:
            tags = ("old",) if product.list_date < cutoff else ()
            iid = self._search_results_tree.insert(
                "",
                "end",
                values=(
                    product.name,
                    f"${product.selling_price:,.2f}",
                    product.supplier,
                ),
                tags=tags,
            )
            self._result_products[iid] = product
        self._search_entry.focus_set()

    def _on_result_select(self, event=None):
        selection = self._search_results_tree.selection()
        tiene_producto = bool(selection) and selection[0] in self._result_products
        self._add_result_btn.configure(
            state="normal" if tiene_producto else "disabled"
        )

    def _add_selected_result(self):
        selection = self._search_results_tree.selection()
        if not selection:
            return
        product = self._result_products.get(selection[0])
        if product is not None:
            self._add_from_catalog(product)

    # ---- Agregar items ----

    def _add_from_catalog(self, product):
        self._items.append({
            "name": product.name,
            "qty": Decimal("1"),
            "unit_price": product.selling_price,
        })
        self._search_entry.delete(0, "end")
        self._clear_results()
        self._render_items()

    def _add_manual(self):
        name = self._manual_entry.get().strip()
        if not name:
            messagebox.showwarning("Advertencia", "Ingrese el nombre del producto")
            return
        self._items.append({
            "name": name,
            "qty": Decimal("1"),
            "unit_price": Decimal("0"),
        })
        self._manual_entry.delete(0, "end")
        self._render_items()

    # ---- Render items ----

    def _render_items(self):
        for iid in self._items_tree.get_children():
            self._items_tree.delete(iid)
        self._items_by_iid.clear()

        grand_total = Decimal("0")
        for idx, item in enumerate(self._items):
            total = item["qty"] * item["unit_price"]
            grand_total += total
            iid = self._items_tree.insert(
                "",
                "end",
                values=(
                    idx + 1,
                    item["name"],
                    str(item["qty"]),
                    f"${item['unit_price']:,.2f}",
                    f"${total:,.2f}",
                ),
            )
            self._items_by_iid[iid] = idx

        self._total_label.configure(text=f"Total: ${grand_total:,.2f}")
        self._export_btn.configure(state="normal" if self._items else "disabled")
        self._clear_edit_form()

    def _on_item_select(self, event=None):
        selection = self._items_tree.selection()
        idx = self._items_by_iid.get(selection[0]) if selection else None
        if idx is None or not (0 <= idx < len(self._items)):
            self._clear_edit_form()
            return
        self._selected_index = idx
        item = self._items[idx]
        self._edit_name_entry.delete(0, "end")
        self._edit_name_entry.insert(0, item["name"])
        self._edit_qty_entry.delete(0, "end")
        self._edit_qty_entry.insert(0, str(item["qty"]))
        self._edit_price_entry.delete(0, "end")
        self._edit_price_entry.insert(0, f"${item['unit_price']:,.2f}")
        self._apply_btn.configure(state="normal")
        self._remove_btn.configure(state="normal")

    def _clear_edit_form(self):
        self._selected_index = None
        self._edit_name_entry.delete(0, "end")
        self._edit_qty_entry.delete(0, "end")
        self._edit_price_entry.delete(0, "end")
        self._apply_btn.configure(state="disabled")
        self._remove_btn.configure(state="disabled")

    # ---- Edicion de campos ----

    def _apply_changes(self):
        idx = self._selected_index
        if idx is None or not (0 <= idx < len(self._items)):
            return
        item = self._items[idx]
        name = self._edit_name_entry.get().strip()
        if name:
            item["name"] = name
        else:
            self._edit_name_entry.delete(0, "end")
            self._edit_name_entry.insert(0, item["name"])
        item["qty"] = self._read_qty(self._edit_qty_entry, item["qty"])
        item["unit_price"] = self._read_price(
            self._edit_price_entry, item["unit_price"]
        )
        self._render_items()

    def _read_qty(self, widget, previous):
        raw = widget.get().replace(",", ".").strip()
        try:
            qty = Decimal(raw)
        except (InvalidOperation, ValueError):
            widget.delete(0, "end")
            widget.insert(0, str(previous))
            return previous
        if qty < 0:
            qty = Decimal("0")
        return qty

    def _read_price(self, widget, previous):
        raw = widget.get().replace("$", "").replace(",", "").strip()
        try:
            price = Decimal(raw)
        except (InvalidOperation, ValueError):
            widget.delete(0, "end")
            widget.insert(0, f"${previous:,.2f}")
            return previous
        if price < 0:
            price = Decimal("0")
        widget.delete(0, "end")
        widget.insert(0, f"${price:,.2f}")
        return price

    def _remove_selected(self):
        idx = self._selected_index
        if idx is None or not (0 <= idx < len(self._items)):
            return
        self._items.pop(idx)
        self._render_items()

    def _clear_all(self):
        self._items.clear()
        self._render_items()

    # ---- Exportar PDF ----

    def _export_pdf(self):
        if not self._items:
            messagebox.showwarning("Advertencia", "No hay items en la boleta")
            return

        client = self._client_entry.get().strip()
        client_name = client or "Consumidor Final"
        safe_name = "".join(c for c in client_name if c.isalnum() or c in " _-")[:40]
        path = filedialog.asksaveasfilename(
            title="Guardar Boleta PDF",
            defaultextension=".pdf",
            initialfile=f"Boleta {safe_name}.pdf",
            filetypes=[("PDF", "*.pdf")],
        )
        if not path:
            return

        pdf_items = [{"name": it["name"], "qty": it["qty"], "unit_price": it["unit_price"]} for it in self._items]
        try:
            generate_boleta_pdf(path, pdf_items, client, self._date_entry.get().strip())
            messagebox.showinfo("Exportado", f"Boleta guardada en:\n{path}")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo guardar el PDF:\n{str(e)}")
