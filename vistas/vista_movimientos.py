# -*- coding: utf-8 -*-
"""Pantallas de Mermas y Uso interno.

Cada pantalla se abre desde el Inicio y usa la barra superior con '← Inicio'.
No hay opción de borrar ni editar registros; las correcciones se agregan como
observaciones ligadas al movimiento.
"""
import re
from datetime import datetime, timedelta
from tkinter import Listbox, filedialog, messagebox, ttk
import customtkinter as ctk

from logica.base_datos import cargar_datos_desde_db
from logica import movimientos as mov
from logica import supervisor as sup


class VistaMovimientos(ctk.CTkFrame):
    def __init__(self, master, colores, tipo, titulo, subtitulo):
        super().__init__(
            master, corner_radius=24, fg_color=colores["blanco_tarjetas"],
            border_width=1, border_color=colores["lila_claro"],
        )
        self.colores = colores
        self.tipo = tipo
        self.titulo = titulo
        self.producto_sel = None  # (codigo, nombre)
        self.filas_actuales = []

        self.grid_columnconfigure(0, weight=4)
        self.grid_columnconfigure(1, weight=7)
        self.grid_rowconfigure(1, weight=1)

        # Encabezado
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.grid(row=0, column=0, columnspan=2, padx=26, pady=(18, 6), sticky="ew")
        top.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            top, text=titulo,
            font=ctk.CTkFont(family="Segoe UI", size=24, weight="bold"),
            text_color=colores["morado_intenso"],
        ).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(
            top, text=subtitulo,
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=colores["texto_secundario"],
        ).grid(row=1, column=0, sticky="w")

        self.lbl_aviso_clave = ctk.CTkLabel(
            top, text="", font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color="#C62828",
        )
        self.lbl_aviso_clave.grid(row=0, column=1, rowspan=2, sticky="e")

        # -------- Columna izquierda: Nuevo registro --------
        izq = ctk.CTkFrame(self, corner_radius=18, fg_color=colores["fondo_principal"])
        izq.grid(row=1, column=0, padx=(24, 10), pady=(6, 18), sticky="nsew")
        izq.grid_columnconfigure(0, weight=1)
        izq.grid_rowconfigure(3, weight=1)

        ctk.CTkLabel(
            izq, text="Nuevo registro",
            font=ctk.CTkFont(family="Segoe UI", size=16, weight="bold"),
            text_color=colores["morado_intenso"],
        ).grid(row=0, column=0, sticky="w", padx=18, pady=(14, 4))

        ctk.CTkLabel(
            izq, text="Buscar producto (nombre o código):",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color=colores["texto_principal"],
        ).grid(row=1, column=0, sticky="w", padx=18, pady=(2, 2))

        self.entry_buscar = ctk.CTkEntry(
            izq, placeholder_text="Ej. Arroz, 1001...",
            font=ctk.CTkFont(family="Segoe UI", size=13),
        )
        self.entry_buscar.grid(row=2, column=0, padx=18, pady=(0, 6), sticky="ew")
        self.entry_buscar.bind("<KeyRelease>", self._buscar_producto)

        self.listbox_prod = Listbox(
            izq, height=5, exportselection=False, font=("Segoe UI", 10),
            selectbackground=colores["lavanda_medio"], relief="flat",
            bg=colores["blanco_tarjetas"], highlightthickness=1,
            highlightcolor=colores["lila_claro"],
        )
        self.listbox_prod.grid(row=3, column=0, padx=18, pady=(0, 6), sticky="nsew")
        self.listbox_prod.bind("<<ListboxSelect>>", self._elegir_producto)

        self.lbl_prod = ctk.CTkLabel(
            izq, text="Producto seleccionado: ninguno",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color=colores["violeta_brillante"], anchor="w", wraplength=340,
        )
        self.lbl_prod.grid(row=4, column=0, sticky="ew", padx=18, pady=(0, 6))

        fila_num = ctk.CTkFrame(izq, fg_color="transparent")
        fila_num.grid(row=5, column=0, padx=18, pady=(0, 6), sticky="ew")
        fila_num.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkLabel(fila_num, text="Cantidad (piezas):", font=("Segoe UI", 12, "bold")).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(fila_num, text="Peso en kg (opcional):", font=("Segoe UI", 12, "bold")).grid(row=0, column=1, sticky="w", padx=(8, 0))
        self.entry_cant = ctk.CTkEntry(fila_num, placeholder_text="Ej. 2", font=("Segoe UI", 13))
        self.entry_cant.grid(row=1, column=0, sticky="ew", pady=(2, 0))
        self.entry_peso = ctk.CTkEntry(fila_num, placeholder_text="Ej. 1.5", font=("Segoe UI", 13))
        self.entry_peso.grid(row=1, column=1, sticky="ew", padx=(8, 0), pady=(2, 0))

        ctk.CTkLabel(izq, text="Motivo o comentario corto:", font=("Segoe UI", 12, "bold")).grid(row=6, column=0, sticky="w", padx=18)
        self.entry_motivo = ctk.CTkEntry(
            izq, placeholder_text="Ej. Bolsa rota, caducado, limpieza...",
            font=("Segoe UI", 13),
        )
        self.entry_motivo.grid(row=7, column=0, padx=18, pady=(2, 6), sticky="ew")

        ctk.CTkLabel(izq, text="Tu nombre:", font=("Segoe UI", 12, "bold")).grid(row=8, column=0, sticky="w", padx=18)
        self.entry_colab = ctk.CTkEntry(izq, placeholder_text="Nombre del colaborador", font=("Segoe UI", 13))
        self.entry_colab.grid(row=9, column=0, padx=18, pady=(2, 10), sticky="ew")

        ctk.CTkButton(
            izq, text="Guardar registro", height=42, corner_radius=12,
            fg_color=colores["exito"], hover_color="#00695C",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            command=self._guardar,
        ).grid(row=10, column=0, padx=18, pady=(0, 14), sticky="ew")

        # -------- Columna derecha: Lista y confirmación --------
        der = ctk.CTkFrame(self, corner_radius=18, fg_color=colores["fondo_principal"])
        der.grid(row=1, column=1, padx=(10, 24), pady=(6, 18), sticky="nsew")
        der.grid_columnconfigure(0, weight=1)
        der.grid_rowconfigure(1, weight=1)

        filtros = ctk.CTkFrame(der, fg_color="transparent")
        filtros.grid(row=0, column=0, padx=14, pady=(12, 6), sticky="ew")
        hoy = datetime.now().date()
        hace_30 = (hoy - timedelta(days=30)).isoformat()

        ctk.CTkLabel(filtros, text="Desde:", font=("Segoe UI", 12)).pack(side="left", padx=(0, 4))
        self.f_desde = ctk.CTkEntry(filtros, width=102, font=("Segoe UI", 12))
        self.f_desde.insert(0, hace_30)
        self.f_desde.pack(side="left", padx=(0, 8))

        ctk.CTkLabel(filtros, text="Hasta:", font=("Segoe UI", 12)).pack(side="left", padx=(0, 4))
        self.f_hasta = ctk.CTkEntry(filtros, width=102, font=("Segoe UI", 12))
        self.f_hasta.insert(0, hoy.isoformat())
        self.f_hasta.pack(side="left", padx=(0, 8))

        self.f_estado = ctk.CTkComboBox(
            filtros, values=["Todos", "Pendiente", "Confirmado"], width=120, font=("Segoe UI", 12),
        )
        self.f_estado.set("Todos")
        self.f_estado.pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            filtros, text="Filtrar", width=74, height=30,
            fg_color=colores["violeta_brillante"], hover_color=colores["morado_intenso"],
            command=self.cargar_registros,
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            filtros, text="Exportar CSV", width=105, height=30,
            fg_color=colores["lavanda_medio"], hover_color=colores["violeta_brillante"],
            text_color=colores["morado_intenso"],
            font=("Segoe UI", 12, "bold"),
            command=self._exportar_csv,
        ).pack(side="right")

        tabla_wrap = ctk.CTkFrame(der, fg_color="#FFFFFF", corner_radius=12)
        tabla_wrap.grid(row=1, column=0, padx=14, pady=4, sticky="nsew")
        tabla_wrap.grid_columnconfigure(0, weight=1)
        tabla_wrap.grid_rowconfigure(0, weight=1)

        cols = ("id", "fecha", "producto", "cant", "peso", "motivo", "colab", "estado", "conf", "obs")
        self.tabla = ttk.Treeview(tabla_wrap, columns=cols, show="headings", selectmode="extended")
        encabezados = [
            ("id", "#", 32, "center"),
            ("fecha", "Fecha y hora", 118, "center"),
            ("producto", "Producto", 158, "w"),
            ("cant", "Cant.", 46, "center"),
            ("peso", "Kg", 44, "center"),
            ("motivo", "Motivo", 112, "w"),
            ("colab", "Colaborador", 88, "w"),
            ("estado", "Estado", 80, "center"),
            ("conf", "Confirmó", 84, "w"),
            ("obs", "Obs.", 38, "center"),
        ]
        for c, tit, an, anc in encabezados:
            self.tabla.heading(c, text=tit)
            self.tabla.column(c, width=an, minwidth=36, anchor=anc)

        estilo = ttk.Style(self)
        estilo.configure("Treeview", font=("Segoe UI", 10), rowheight=26)
        estilo.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))

        sc_y = ctk.CTkScrollbar(tabla_wrap, command=self.tabla.yview)
        self.tabla.configure(yscrollcommand=sc_y.set)
        self.tabla.grid(row=0, column=0, sticky="nsew", padx=(6, 0), pady=6)
        sc_y.grid(row=0, column=1, sticky="ns", pady=6, padx=(0, 4))

        acciones = ctk.CTkFrame(der, fg_color="transparent")
        acciones.grid(row=2, column=0, padx=14, pady=(6, 12), sticky="ew")

        ctk.CTkButton(
            acciones, text="Agregar observación", width=155, height=34,
            fg_color=colores["violeta_brillante"], hover_color=colores["morado_intenso"],
            command=self._agregar_observacion,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            acciones, text="Ver observaciones", width=140, height=34,
            fg_color=colores["blanco_tarjetas"], hover_color=colores["lila_claro"],
            text_color=colores["morado_intenso"], border_width=1, border_color=colores["lila_claro"],
            command=self._ver_observaciones,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            acciones, text="Confirmar seleccionados", width=185, height=34,
            fg_color=colores["exito"], hover_color="#00695C",
            font=("Segoe UI", 13, "bold"),
            command=self._confirmar_seleccionados,
        ).pack(side="right")

    # ------------------------------------------------------------ acciones
    def refrescar(self):
        if sup.existe_clave():
            self.lbl_aviso_clave.configure(text="")
        else:
            self.lbl_aviso_clave.configure(text="Aviso: falta crear la clave de supervisor en Administrador.")
        self.cargar_registros()

    def _buscar_producto(self, _event=None):
        texto = self.entry_buscar.get().lower().strip()
        self.listbox_prod.delete(0, ctk.END)
        if not texto:
            return
        df = cargar_datos_desde_db()
        if df.empty:
            return
        palabras = texto.split()
        nom = df["nombre"].astype(str).str.lower()
        cod = df["codigo"].astype(str).str.replace(r"\.0$", "", regex=True).str.lower()
        mask = nom.apply(lambda x: all(p in x for p in palabras)) | cod.str.contains(texto, regex=False)
        for _, row in df[mask].head(30).iterrows():
            c_txt = str(row.get("codigo", "")).replace(".0", "").strip()
            self.listbox_prod.insert(ctk.END, f"{row.get('nombre', '')} [{c_txt}]")

    def _elegir_producto(self, _event=None):
        sel = self.listbox_prod.curselection()
        if not sel:
            return
        txt = self.listbox_prod.get(sel[0])
        m = re.search(r"^(.*)\s+\[(.*?)\]$", txt)
        if m:
            self.producto_sel = (m.group(2).strip(), m.group(1).strip())
            self.lbl_prod.configure(text=f"Seleccionado: {self.producto_sel[1]} [{self.producto_sel[0]}]")

    def _guardar(self):
        if not self.producto_sel:
            messagebox.showwarning("Falta producto", "Busca y selecciona un producto de la lista.", parent=self)
            return
        try:
            mov.registrar_movimiento(
                tipo=self.tipo,
                codigo=self.producto_sel[0],
                nombre_producto=self.producto_sel[1],
                cantidad=self.entry_cant.get(),
                peso_kg=self.entry_peso.get(),
                motivo=self.entry_motivo.get(),
                colaborador=self.entry_colab.get(),
            )
        except Exception as ex:
            messagebox.showwarning("Revisa los datos", str(ex), parent=self)
            return

        self.entry_cant.delete(0, "end")
        self.entry_peso.delete(0, "end")
        self.entry_motivo.delete(0, "end")
        self.cargar_registros()
        messagebox.showinfo("Guardado", "Registro guardado como Pendiente.", parent=self)

    def cargar_registros(self):
        for item in self.tabla.get_children():
            self.tabla.delete(item)
        try:
            self.filas_actuales = mov.listar_movimientos(
                self.tipo, self.f_desde.get(), self.f_hasta.get(), self.f_estado.get(),
            )
        except Exception as ex:
            messagebox.showerror("Error", str(ex), parent=self)
            return
        for r in self.filas_actuales:
            peso = "" if r["peso_kg"] is None else f"{r['peso_kg']:g}"
            cant = f"{r['cantidad']:g}"
            self.tabla.insert(
                "", "end", iid=str(r["id"]),
                values=(
                    r["id"], r["fecha_hora"], r["nombre_producto"], cant, peso,
                    r["motivo"], r["colaborador"], r["estado"],
                    r["confirmado_por"] or "", r["num_obs"],
                ),
            )

    def _ids_seleccionados(self):
        return [int(x) for x in self.tabla.selection()]

    def _agregar_observacion(self):
        ids = self._ids_seleccionados()
        if len(ids) != 1:
            messagebox.showinfo("Observación", "Selecciona un solo registro de la lista.", parent=self)
            return
        mid = ids[0]
        win = ctk.CTkToplevel(self)
        win.title(f"Observación al registro #{mid}")
        win.geometry("430x270")
        win.resizable(False, False)
        win.transient(self.winfo_toplevel())

        ctk.CTkLabel(
            win, text=f"Agregar observación al registro #{mid}",
            font=("Segoe UI", 16, "bold"), text_color=self.colores["morado_intenso"],
        ).pack(pady=(16, 4))
        ctk.CTkLabel(
            win, text="Los registros no se borran ni se editan; aquí queda anotada la corrección.",
            font=("Segoe UI", 11), text_color=self.colores["texto_secundario"], wraplength=390,
        ).pack(pady=(0, 10))

        ctk.CTkLabel(win, text="¿Quién agrega la observación?:", font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=24)
        e_autor = ctk.CTkEntry(win, width=380, placeholder_text="Tu nombre")
        e_autor.pack(padx=24, pady=(2, 8))

        ctk.CTkLabel(win, text="Observación / corrección:", font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=24)
        e_txt = ctk.CTkEntry(win, width=380, placeholder_text="Ej. Se capturó 2 en vez de 1 por error")
        e_txt.pack(padx=24, pady=(2, 12))

        def guardar():
            try:
                mov.agregar_observacion(mid, e_autor.get(), e_txt.get())
            except Exception as ex:
                messagebox.showwarning("Revisa los datos", str(ex), parent=win)
                return
            win.destroy()
            self.cargar_registros()

        fila = ctk.CTkFrame(win, fg_color="transparent")
        fila.pack(pady=4)
        ctk.CTkButton(fila, text="Guardar", width=120, fg_color="#2E7D32", hover_color="#1B5E20", command=guardar).pack(side="left", padx=6)
        ctk.CTkButton(fila, text="Cancelar", width=120, fg_color="gray60", command=win.destroy).pack(side="left", padx=6)
        win.after(100, lambda: (win.lift(), win.focus_force(), e_autor.focus_set()))
        try:
            win.grab_set()
        except Exception:
            pass

    def _ver_observaciones(self):
        ids = self._ids_seleccionados()
        if len(ids) != 1:
            messagebox.showinfo("Observaciones", "Selecciona un solo registro de la lista.", parent=self)
            return
        mid = ids[0]
        obs, bit = mov.listar_observaciones(mid)
        win = ctk.CTkToplevel(self)
        win.title(f"Historial del registro #{mid}")
        win.geometry("520x380")
        win.transient(self.winfo_toplevel())

        ctk.CTkLabel(
            win, text=f"Observaciones y confirmación — Registro #{mid}",
            font=("Segoe UI", 16, "bold"), text_color=self.colores["morado_intenso"],
        ).pack(anchor="w", padx=20, pady=(16, 8))

        caja = ctk.CTkTextbox(win, font=("Segoe UI", 12))
        caja.pack(fill="both", expand=True, padx=20, pady=(0, 10))
        lineas = []
        if obs:
            lineas.append("OBSERVACIONES:")
            for o in obs:
                lineas.append(f"  [{o['fecha_hora']}] {o['autor']}: {o['texto']}")
        else:
            lineas.append("Sin observaciones registradas.")
        lineas.append("")
        if bit:
            lineas.append("BITÁCORA DE CONFIRMACIÓN:")
            for b in bit:
                lineas.append(f"  [{b['fecha_hora']}] {b['accion']} por {b['usuario']} — {b['detalle']}")
        else:
            lineas.append("Aún pendiente de confirmación.")
        caja.insert("1.0", "\n".join(lineas))
        caja.configure(state="disabled")

        ctk.CTkButton(win, text="Cerrar", width=110, fg_color="#2E7D32", command=win.destroy).pack(pady=(0, 14))
        win.after(100, win.lift)

    def _confirmar_seleccionados(self):
        ids = self._ids_seleccionados()
        if not ids:
            messagebox.showinfo("Confirmar", "Selecciona uno o varios registros pendientes de la lista.", parent=self)
            return
        ok, nombre = sup.pedir_clave_supervisor(self.winfo_toplevel(), titulo="Confirmar movimientos")
        if not ok:
            return
        try:
            n = mov.confirmar_movimientos(ids, nombre)
        except Exception as ex:
            messagebox.showerror("Error", str(ex), parent=self)
            return
        self.cargar_registros()
        if n == 0:
            messagebox.showinfo("Sin cambios", "Los registros seleccionados ya estaban confirmados.", parent=self)
        else:
            messagebox.showinfo("Confirmado", f"Se confirmaron {n} registro(s) por {nombre}.", parent=self)

    def _exportar_csv(self):
        if not self.filas_actuales:
            messagebox.showinfo("Exportar CSV", "No hay registros en la vista actual para exportar.", parent=self)
            return
        nombre_def = f"{self.tipo.lower()}_{datetime.now().strftime('%Y%m%d')}.csv"
        ruta = filedialog.asksaveasfilename(
            parent=self, defaultextension=".csv", initialfile=nombre_def,
            filetypes=[("Archivo CSV", "*.csv")],
        )
        if not ruta:
            return
        try:
            mov.exportar_csv(ruta, self.filas_actuales)
            messagebox.showinfo("Exportado", f"Archivo guardado en:\n{ruta}", parent=self)
        except Exception as ex:
            messagebox.showerror("Error", str(ex), parent=self)
