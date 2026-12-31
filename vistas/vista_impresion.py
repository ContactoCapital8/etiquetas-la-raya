import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox, Listbox
import pandas as pd
import re
from datetime import datetime

from logica.base_datos import cargar_datos_desde_db, obtener_conexion_db, obtener_grupos_unicos
from logica.impresora_precios import motor_de_impresion
from vistas.selector_tipo import SelectorTipoEtiqueta

class VistaImpresion(ctk.CTkFrame):
    def __init__(self, master, colores):
        super().__init__(master, corner_radius=30, fg_color=colores["blanco_tarjetas"], 
                         border_width=1, border_color=colores["lila_claro"])
        self.colores = colores
        self.advertencia_mostrada = False

        self.grid_columnconfigure((0, 1), weight=1)
        # Filas de las tarjetas: izquierda "Por Búsqueda" ocupa las 3; derecha 3 filas apiladas.
        self.grid_rowconfigure((1, 2, 3), weight=1)

        frame_top = ctk.CTkFrame(self, fg_color="transparent")
        frame_top.grid(row=0, column=0, columnspan=2, padx=40, pady=(30, 10), sticky="ew")
        frame_top.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(frame_top, text="Impresión de Etiquetas", 
                     font=ctk.CTkFont(family="Segoe UI", size=26, weight="bold"), 
                     text_color=colores["morado_intenso"]).grid(row=0, column=0, sticky="w")
        
        self.btn_db = ctk.CTkButton(frame_top, text="🗄️ ACTUALIZAR PRECIOS (Desde SRV)", height=42, corner_radius=12,
                                    fg_color=colores["lavanda_medio"], hover_color=colores["violeta_brillante"],
                                    font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"), 
                                    command=self.sincronizar_portapapeles)
        self.btn_db.grid(row=0, column=1, sticky="e")
        # En ventanas angostas el botón baja debajo del título para que no se corte.
        self._btn_db_abajo = False
        frame_top.bind("<Configure>", self._acomodar_encabezado)

        # Tipo de etiqueta: Normal | ¡Oferta! | Promo grande
        self.selector_tipo = SelectorTipoEtiqueta(frame_top, colores, al_cambiar=self.cambio_tipo,
                                                  obtener_fila=self.fila_para_vista_previa)
        self.selector_tipo.grid(row=1, column=0, columnspan=2, pady=(12, 0), sticky="w")

        # Precio de promoción (solo se ve cuando se elige una promoción)
        self.frame_promo = ctk.CTkFrame(frame_top, fg_color=colores["rosa_pastel"], corner_radius=12)
        ctk.CTkLabel(self.frame_promo, text="Precio de promoción  $",
                     font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
                     text_color=colores["morado_intenso"]).pack(side="left", padx=(14, 6), pady=8)
        self.entry_promo = ctk.CTkEntry(self.frame_promo, width=110, height=34, placeholder_text="Opcional",
                                        justify="center", font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
                                        fg_color=colores["blanco_tarjetas"], border_color=colores["lavanda_medio"])
        self.entry_promo.pack(side="left", pady=8)
        ctk.CTkLabel(self.frame_promo, text="Si lo dejas vacío se usa el precio normal.",
                     font=ctk.CTkFont(family="Segoe UI", size=12, slant="italic"),
                     text_color=colores["texto_secundario"]).pack(side="left", padx=(10, 14), pady=8)

        self.var_opcion = ctk.IntVar(value=4)

        # Columna derecha, de arriba a abajo: Grupo, Código Único, Última Actualización.
        self.t2 = self.crear_tarjeta_base(1, 1, "Por Grupo de Productos", "Filtra por categoría.", 2)
        self.combo_grupos = ctk.CTkComboBox(self.t2, values=["Cargando..."], font=ctk.CTkFont(family="Segoe UI", size=13), 
                                            fg_color=colores["blanco_tarjetas"], border_color=colores["lila_claro"])
        self.combo_grupos.pack(padx=25, pady=(0, 10), fill="x")

        # Columna izquierda: "Por Búsqueda" grande, a toda la altura.
        self.t3 = self.crear_tarjeta_base(1, 0, "Por Búsqueda", "Escribe para buscar un producto.", 4)
        self.t3.grid_configure(rowspan=3)
        self.entry_buscar = ctk.CTkEntry(self.t3, placeholder_text="Ej. Avena, Bolsa negra...", font=ctk.CTkFont(family="Segoe UI", size=14))
        self.entry_buscar.pack(padx=25, pady=(0, 5), fill="x")
        self.entry_buscar.bind("<KeyRelease>", self.realizar_busqueda)
        
        self.listbox_res = Listbox(self.t3, height=4, exportselection=False, font=("Segoe UI", 11), selectbackground=colores["lavanda_medio"], 
                                   relief="flat", bg=colores["blanco_tarjetas"], highlightthickness=1, highlightcolor=colores["lila_claro"])
        self.listbox_res.pack(padx=25, pady=(0, 20), fill="both", expand=True)

        self.t4 = self.crear_tarjeta_base(2, 1, "Código Único", "Teclea o escanea el ID exacto.", 3)
        self.t1 = self.crear_tarjeta_base(3, 1, "Última Actualización", "Imprime los cambios recientes.", 1)
        self.entry_unico = ctk.CTkEntry(self.t4, placeholder_text="ID del producto...", justify="center", 
                                        font=ctk.CTkFont(family="Segoe UI", size=18, weight="bold"))
        self.entry_unico.pack(padx=25, pady=(0, 10), fill="x")
        self.entry_unico.bind("<Return>", lambda e: self.ejecutar_impresion())

        self.btn_imprimir = ctk.CTkButton(self, text="🖨 IMPRIMIR SELECCIÓN", height=55, corner_radius=15,
                                          fg_color=colores["exito"], hover_color="#00A892",
                                          font=ctk.CTkFont(family="Segoe UI", size=16, weight="bold"), 
                                          command=self.ejecutar_impresion)
        self.btn_imprimir.grid(row=4, column=0, columnspan=2, padx=40, pady=(10, 30), sticky="ew")

        self.btn_personalizada = ctk.CTkButton(
            self.cont_ultima, text="Etiqueta personalizada", height=38, corner_radius=12,
            fg_color="#D67B0C", hover_color="#B56808", text_color="#FFFFFF",
            bg_color=colores["blanco_tarjetas"],
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            command=lambda: self.winfo_toplevel().mostrar_vista("Personalizada"))
        escala = self._get_widget_scaling() or 1
        tk.Place.place(self.btn_personalizada, x=0, rely=1, y=0, anchor="sw",
                       relwidth=1, height=round(40 * escala))

        # Mantener el mismo tamaño solicitado que tenía la tarjeta original.
        self.update_idletasks()
        radio_ultima, desc_ultima = self._contenido_ultima

        def dimensiones_originales():
            return self.t1.winfo_reqwidth(), self.t1.winfo_reqheight()

        original = list(dimensiones_originales())

        def ajustar_contenedor(_e=None):
            w, h = original
            if int(self.cont_ultima.cget("width")) != w or int(self.cont_ultima.cget("height")) != h:
                self.cont_ultima.configure(width=w, height=h)

        compacto = [False]

        def acomodar_ultima(_e=None):
            alto = self.cont_ultima.winfo_height()
            es_compacto = alto > 1 and alto - round(48 * escala) < original[1]
            reservado = 34 if es_compacto else 48
            tk.Place.place_configure(self.t1, height=-round(reservado * escala))
            tk.Place.place_configure(self.btn_personalizada, height=round((28 if es_compacto else 40) * escala))
            if es_compacto != compacto[0]:
                compacto[0] = es_compacto
                radio_ultima.pack_forget()
                desc_ultima.pack_forget()
                if es_compacto:
                    radio_ultima.pack(side="left", anchor="center", padx=(25, 12), pady=0)
                    desc_ultima.pack(side="left", anchor="center", padx=(0, 10), pady=0)
                else:
                    radio_ultima.pack(anchor="w", padx=25, pady=(10, 2))
                    desc_ultima.pack(anchor="w", padx=55, pady=(0, 6))

        ajustar_contenedor()
        self.cont_ultima.bind("<Configure>", acomodar_ultima, add="+")
        
        self.actualizar_combobox()

    def _acomodar_encabezado(self, event=None):
        """Si el título y el botón no caben lado a lado, pone el botón debajo (a la derecha)."""
        try:
            ancho = self.btn_db.master.winfo_width()
            titulo = self.btn_db.master.grid_slaves(row=0, column=0)[0]
            necesario = titulo.winfo_reqwidth() + self.btn_db.winfo_reqwidth() + 20
            abajo = ancho > 1 and ancho < necesario
            if abajo != self._btn_db_abajo:
                self._btn_db_abajo = abajo
                if abajo:
                    self.btn_db.grid_configure(row=1, column=0, columnspan=2, sticky="e", pady=(10, 0))
                    self.selector_tipo.grid_configure(row=2)
                    self.frame_promo.grid_configure(row=3)
                else:
                    self.btn_db.grid_configure(row=0, column=1, columnspan=1, sticky="e", pady=0)
                    self.selector_tipo.grid_configure(row=1)
                    self.frame_promo.grid_configure(row=2)
        except Exception:
            pass

    # ------------------------------------------------- tipo de etiqueta
    def cambio_tipo(self, tipo):
        if self.selector_tipo.es_promo():
            self.frame_promo.grid(row=3 if self._btn_db_abajo else 2, column=0, columnspan=2, pady=(10, 0), sticky="w")
            self.btn_imprimir.configure(text="🖨 IMPRIMIR PROMOCIÓN")
        else:
            self.frame_promo.grid_remove()
            self.btn_imprimir.configure(text="🖨 IMPRIMIR SELECCIÓN")

    def leer_precio_promo(self):
        """None si no aplica / vacío, el número si es válido, False si es inválido."""
        if not self.selector_tipo.es_promo():
            return None
        txt = self.entry_promo.get().replace("$", "").replace(",", "").strip()
        if not txt:
            return None
        try:
            v = float(txt)
            if v <= 0:
                raise ValueError
            return round(v, 2)
        except ValueError:
            messagebox.showwarning("Precio de promoción", "Escribe un precio de promoción válido (ej. 25.50) o déjalo vacío.")
            return False

    def preparar_df(self, df, precio_promo):
        df = df.copy()
        if precio_promo:
            df["precio_promo"] = precio_promo
        return df

    def imprimir_df(self, df, precio_promo=None):
        exito, msj = motor_de_impresion(self.preparar_df(df, precio_promo),
                                        nombre_diseno=self.selector_tipo.get())
        if not exito: messagebox.showerror("Error", msj)

    def _buscar_por_codigo(self, df, cod):
        temp = df["codigo"].astype(str).str.replace(r'\.0$', '', regex=True).str.strip()
        return df[temp == str(cod).strip()]

    def fila_para_vista_previa(self):
        """Producto seleccionado (búsqueda o código) o uno de ejemplo."""
        df = cargar_datos_desde_db()
        if df.empty:
            messagebox.showinfo("Vista previa", "No hay productos en la base de datos.")
            return None
        elegido = pd.DataFrame()
        sel = self.listbox_res.curselection()
        if sel:
            m = re.search(r'\[(.*?)\]$', self.listbox_res.get(sel[0]))
            if m: elegido = self._buscar_por_codigo(df, m.group(1))
        if elegido.empty and self.entry_unico.get().strip():
            elegido = self._buscar_por_codigo(df, self.entry_unico.get())
        if elegido.empty:
            precios = pd.to_numeric(df["precio_unitario"], errors="coerce").fillna(0)
            elegido = df[precios > 0].head(1)
            if elegido.empty: elegido = df.head(1)
        promo = self.leer_precio_promo()
        if promo is False: return None
        return self.preparar_df(elegido, promo).iloc[0]

    def crear_tarjeta_base(self, row, col, titulo, desc, valor):
        if valor == 1:
            # El contenedor ocupa exactamente la celda original de la tarjeta.
            cont = tk.Frame(self, bg=self.colores["blanco_tarjetas"], bd=0, highlightthickness=0)
            escala = self._get_widget_scaling() or 1
            cont.grid(row=row, column=col, padx=round(20 * escala), pady=round(6 * escala), sticky="nsew")
            tarjeta = ctk.CTkFrame(cont, corner_radius=20, fg_color=self.colores["fondo_principal"],
                                   bg_color=self.colores["blanco_tarjetas"])
            escala = self._get_widget_scaling() or 1
            tk.Place.place(tarjeta, x=0, y=0, relwidth=1, relheight=1, height=-round(48 * escala))
            self.cont_ultima = cont
        else:
            tarjeta = ctk.CTkFrame(self, corner_radius=20, fg_color=self.colores["fondo_principal"])
            tarjeta.grid(row=row, column=col, padx=20, pady=6, sticky="nsew")
        rb = ctk.CTkRadioButton(tarjeta, text=titulo, variable=self.var_opcion, value=valor, 
                                font=ctk.CTkFont(family="Segoe UI", size=16, weight="bold"), 
                                text_color=self.colores["morado_intenso"], fg_color=self.colores["violeta_brillante"], 
                                hover_color=self.colores["lavanda_medio"])
        rb.pack(anchor="w", padx=25, pady=(10, 2))
        descripcion = ctk.CTkLabel(tarjeta, text=desc, font=ctk.CTkFont(family="Segoe UI", size=12), 
                     text_color=self.colores["texto_secundario"])
        descripcion.pack(anchor="w", padx=55, pady=(0, 6))
        if valor == 1:
            self._contenido_ultima = (rb, descripcion)
        return tarjeta

    def actualizar_combobox(self):
        grupos = obtener_grupos_unicos()
        if grupos:
            self.combo_grupos.configure(values=grupos)
            self.combo_grupos.set(grupos[0])
        else:
            self.combo_grupos.configure(values=["Sin datos"])
            self.combo_grupos.set("Sin datos")

    def realizar_busqueda(self, event):
        texto = self.entry_buscar.get().lower().strip()
        self.listbox_res.delete(0, ctk.END)
        if not texto: return
        df = cargar_datos_desde_db()
        if df.empty: return
        palabras = texto.split()
        mask = df['nombre'].astype(str).str.lower().apply(lambda x: all(p in x for p in palabras))
        for _, row in df[mask].head(30).iterrows():
            self.listbox_res.insert(ctk.END, f"{str(row.get('nombre', ''))} [{str(row.get('codigo', '')).replace('.0', '')}]")

    def sincronizar_portapapeles(self):
        try:
            df_nuevo = pd.read_clipboard(sep='\t', dtype=str)
            df_nuevo.columns = df_nuevo.columns.astype(str).str.strip()
            if 'Código 1' not in df_nuevo.columns:
                messagebox.showwarning("Error", "No detecté la tabla correcta. ¡Ve al SRV, selecciona todo y dale Copiar!")
                return
            df_nuevo.rename(columns={
                'Código 1': 'codigo', 'Nombre': 'nombre', 'Grupo': 'grupo', 
                'Existencia': 'existencia', 'Precio 1': 'precio_unitario', 
                'Precio 2': 'precio_3_piezas', 'Precio 3': 'precio_mayoreo', 'Precio 5': 'precio_caja'
            }, inplace=True)
            columnas_esperadas = ['codigo', 'nombre', 'grupo', 'existencia', 'precio_unitario', 'precio_3_piezas', 'precio_mayoreo', 'precio_caja']
            for col in columnas_esperadas:
                if col not in df_nuevo.columns: 
                    df_nuevo[col] = '0.0' if 'precio' in col or col == 'existencia' else ''
            df_nuevo['codigo'] = df_nuevo['codigo'].astype(str).str.strip().str.replace(r'\.0$', '', regex=True)
            for col in ['precio_unitario', 'precio_3_piezas', 'precio_mayoreo', 'precio_caja', 'existencia']:
                df_nuevo[col] = pd.to_numeric(df_nuevo[col], errors='coerce').fillna(0).round(2)
            
            conn = obtener_conexion_db()
            df_actual = pd.read_sql_query("SELECT * FROM Productos", conn)
            c = conn.cursor()
            nuevos, act = 0, 0
            fecha = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            for idx, row in df_nuevo.iterrows():
                cod = row['codigo']
                prod_ex = df_actual[df_actual['codigo'] == cod] if not df_actual.empty else pd.DataFrame()

                if prod_ex.empty:
                    nuevos += 1
                    c.execute("INSERT INTO Historial_Precios (fecha, tipo_movimiento, codigo, nombre, precio_anterior, precio_nuevo) VALUES (?, ?, ?, ?, ?, ?)",
                              (fecha, "ALTA NUEVA", cod, row['nombre'], 0.0, row['precio_unitario']))
                else:
                    p_ant = float(prod_ex.iloc[0]['precio_unitario'])
                    p_nue = float(row['precio_unitario'])
                    if p_ant != p_nue:
                        act += 1
                        c.execute("INSERT INTO Historial_Precios (fecha, tipo_movimiento, codigo, nombre, precio_anterior, precio_nuevo) VALUES (?, ?, ?, ?, ?, ?)",
                                  (fecha, "CAMBIO PRECIO", cod, row['nombre'], p_ant, p_nue))
            
            df_nuevo[columnas_esperadas].to_sql('Productos', conn, if_exists='replace', index=False)
            conn.commit()
            conn.close()
            
            self.actualizar_combobox()
            self.advertencia_mostrada = False 
            messagebox.showinfo("Éxito", f"¡Actualización perfecta!\nSe importaron {len(df_nuevo)} productos.\nNuevos: {nuevos} | Actualizados: {act}")
        except Exception as e:
            messagebox.showerror("Error al pegar", f"No se pudo sincronizar el portapapeles.\nDetalle: {e}")

    def abrir_selector(self, df_grupo):
        top = ctk.CTkToplevel(self)
        top.title("Selección de Productos")
        top.geometry("750x650")
        top.configure(fg_color=self.colores["fondo_principal"])
        top.transient(self.winfo_toplevel())
        top.grab_set()

        ctk.CTkLabel(top, text="Desmarca los productos que no deseas imprimir", 
                     font=ctk.CTkFont(family="Segoe UI", size=18, weight="bold"), 
                     text_color=self.colores["morado_intenso"]).pack(pady=20)
        scroll_frame = ctk.CTkScrollableFrame(top, fg_color=self.colores["blanco_tarjetas"], corner_radius=15)
        scroll_frame.pack(fill="both", expand=True, padx=20, pady=(0, 10))

        df_grupo = df_grupo.copy()
        df_grupo["_sort_existencia"] = pd.to_numeric(df_grupo.get("existencia", 0), errors='coerce').fillna(0)
        df_grupo = df_grupo.sort_values(by="_sort_existencia", ascending=False)
        referencias = []
        for i, r in df_grupo.iterrows():
            cant_num = int(r["_sort_existencia"])
            hay_ex = cant_num > 0
            var = ctk.IntVar(value=1 if hay_ex else 0)
            texto_chk = f"{str(r.get('nombre', ''))[:40]} [{str(r.get('codigo', '')).strip()}]  --  Exis: {cant_num}"
            color_txt = self.colores["texto_principal"] if hay_ex else self.colores["texto_secundario"]
            chk = ctk.CTkCheckBox(scroll_frame, text=texto_chk, variable=var, font=ctk.CTkFont(family="Segoe UI", size=13), 
                                  text_color=color_txt, fg_color=self.colores["exito"], hover_color=self.colores["lavanda_medio"])
            chk.pack(anchor="w", pady=6, padx=15)
            referencias.append((i, var))

        f_botones = ctk.CTkFrame(top, fg_color="transparent")
        f_botones.pack(fill="x", padx=20, pady=15)
        ctk.CTkButton(f_botones, text="☑ Marcar Todos", fg_color=self.colores["lavanda_medio"], 
                      command=lambda: [v.set(1) for _, v in referencias]).pack(side="left", padx=10)
        ctk.CTkButton(f_botones, text="☐ Quitar Selección", fg_color=self.colores["texto_secundario"], 
                      command=lambda: [v.set(0) for _, v in referencias]).pack(side="left", padx=10)

        def confirmar():
            indices = [idx for idx, v in referencias if v.get() == 1]
            if not indices: return
            promo = self.leer_precio_promo()
            if promo is False: return
            if promo and len(indices) > 1:
                if not messagebox.askyesno("Precio de promoción",
                        f"¿Poner el MISMO precio de promoción (${promo:,.2f}) a los {len(indices)} productos?\n\n"
                        "Si dices que no, cada uno sale con su precio normal.", parent=top):
                    promo = None
            self.imprimir_df(df_grupo.loc[indices], promo)
            top.destroy()

        ctk.CTkButton(f_botones, text="IMPRIMIR SELECCIONADOS", fg_color=self.colores["exito"], 
                      font=ctk.CTkFont(weight="bold"), command=confirmar).pack(side="right", padx=10)

    def ejecutar_impresion(self):
        if not self.advertencia_mostrada:
            resp = messagebox.askyesno("⚠ ADVERTENCIA", "¿Ya copiaste y pegaste los precios de hoy desde el SRV?\n\nSi no lo has hecho, imprimirás precios viejos.")
            if not resp: return
            self.advertencia_mostrada = True

        df = cargar_datos_desde_db()
        if df.empty: return

        op = self.var_opcion.get()
        productos_a_imprimir = pd.DataFrame()
        if self.leer_precio_promo() is False: return

        try:
            if op == 4: 
                seleccion = self.listbox_res.curselection()
                if not seleccion: return
                match = re.search(r'\[(.*?)\]$', self.listbox_res.get(seleccion[0]))
                if match:
                    cod = match.group(1).strip()
                    df["temp_str"] = df["codigo"].astype(str).str.replace(r'\.0$', '', regex=True).str.strip()
                    productos_a_imprimir = df[df["temp_str"] == cod]
            elif op == 3: 
                val = str(self.entry_unico.get()).strip()
                if val:
                    df["temp_str"] = df["codigo"].astype(str).str.replace(r'\.0$', '', regex=True).str.strip()
                    productos_a_imprimir = df[df["temp_str"] == val]
            elif op == 2: 
                grupo = self.combo_grupos.get()
                df_grupo = df[df["grupo"].astype(str) == grupo]
                if not df_grupo.empty: self.abrir_selector(df_grupo)
                return 
            elif op == 1:
                conn = obtener_conexion_db()
                df_historial = pd.read_sql_query("SELECT MAX(fecha) as u_fecha FROM Historial_Precios", conn)
                ultima_fecha = df_historial['u_fecha'].iloc[0] if not df_historial.empty else None
                
                if not ultima_fecha:
                    messagebox.showinfo("Vacío", "Aún no hay cambios registrados.")
                    conn.close()
                    return
                    
                query = "SELECT DISTINCT p.codigo, p.nombre, p.grupo, p.existencia, p.precio_unitario, p.precio_3_piezas, p.precio_mayoreo, p.precio_caja FROM Productos p JOIN Historial_Precios h ON p.codigo = h.codigo WHERE h.fecha = ?"
                df_cambios = pd.read_sql_query(query, conn, params=(ultima_fecha,))
                conn.close()
                if df_cambios.empty: messagebox.showinfo("Vacío", "No hay productos en la última actualización.")
                else: self.abrir_selector(df_cambios)
                return

            if not productos_a_imprimir.empty:
                self.imprimir_df(productos_a_imprimir, self.leer_precio_promo())

        except Exception as e: 
            messagebox.showerror("Error", str(e))