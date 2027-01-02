# -*- coding: utf-8 -*-
"""Pantalla de Asistencia (Checador + Mis registros + Panel Supervisor / RRHH).

- Checador: PIN + 4 botones (Entrada, Salida a comida,
  Regreso de comida, Salida) con sugerencia automática del siguiente tipo.
- Mis registros / Aclaración: el colaborador consulta solo sus registros con su PIN.
- Supervisor / RRHH: protegido con la clave de supervisor (empleados, incidencias,
  registro alternativo, aclaraciones, reportes CSV/JSON/PDF, integridad, empresa,
  sucursales, turnos y tolerancias).
"""
from datetime import datetime, timedelta
from tkinter import filedialog, messagebox, ttk
import customtkinter as ctk
from PIL import Image, ImageDraw

from logica import asistencia as asi
from logica import reporte_pdf
from logica import supervisor as sup


def _icono_boton_checada(tipo, tam=34):
    """Iconos blancos de los 4 botones de checada (entrada, comida, regreso, salida)."""
    n = 160
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    W = "#FFFFFF"
    w = 12
    if tipo == "ENTRADA":  # puerta con flecha hacia adentro
        d.line((30, 146, 30, 16, 104, 16, 104, 146), fill=W, width=w)
        d.line((16, 146, 146, 146), fill=W, width=w)
        d.ellipse((84, 76, 96, 88), fill=W)
        d.line((150, 80, 112, 80), fill=W, width=w)
        d.polygon([(124, 60), (124, 100), (104, 80)], fill=W)
    elif tipo == "SALIDA_COMIDA":  # tenedor y cuchillo
        d.line((48, 16, 48, 146), fill=W, width=w)
        for xx in (30, 48, 66):
            d.line((xx, 14, xx, 58), fill=W, width=9)
        d.line((30, 56, 66, 56), fill=W, width=9)
        d.polygon([(112, 14), (128, 40), (122, 80), (104, 80), (100, 40)], fill=W)
        d.line((113, 78, 113, 146), fill=W, width=w)
    elif tipo == "REGRESO_COMIDA":  # caja (cubo) de regreso
        d.polygon([(80, 12), (146, 46), (80, 80), (14, 46)], outline=W, width=w)
        d.line((14, 46, 14, 116, 80, 150, 146, 116, 146, 46), fill=W, width=w)
        d.line((80, 80, 80, 150), fill=W, width=w)
    elif tipo == "SALIDA":  # puerta con flecha hacia afuera
        d.line((30, 146, 30, 16, 96, 16, 96, 146), fill=W, width=w)
        d.line((16, 146, 120, 146), fill=W, width=w)
        d.ellipse((76, 76, 88, 88), fill=W)
        d.line((104, 80, 140, 80), fill=W, width=w)
        d.polygon([(128, 60), (128, 100), (150, 80)], fill=W)
    return im.resize((tam, tam), Image.LANCZOS)


class VistaAsistencia(ctk.CTkFrame):
    def __init__(self, master, colores, cambiar_pin=None):
        super().__init__(
            master, corner_radius=24, fg_color=colores["blanco_tarjetas"],
            border_width=1, border_color=colores["lila_claro"],
        )
        self.colores = colores
        self.cambiar_pin = cambiar_pin
        self.supervisor_activo = ""
        self.ultimo_reporte = None
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.panel_checador = self._crear_checador()
        self.panel_supervisor = self._crear_panel_supervisor()
        self.mostrar_checador()
        self._tick_reloj()

    def refrescar(self):
        cfg = asi.obtener_config()
        suc = cfg.get("sucursal_pc") or "Sucursal sin asignar"
        self.lbl_sucursal_chk.configure(text=f"Sucursal: {suc}")
        if self.panel_supervisor.winfo_ismapped():
            self._cargar_todo_supervisor()

    def mostrar_checador(self):
        self.panel_supervisor.grid_forget()
        self.supervisor_activo = ""
        self.panel_checador.grid(row=0, column=0, sticky="nsew", padx=24, pady=16)
        self.refrescar()

    def mostrar_supervisor(self, nombre_sup):
        self.supervisor_activo = nombre_sup
        self.panel_checador.grid_forget()
        self.panel_supervisor.grid(row=0, column=0, sticky="nsew", padx=18, pady=12)
        self.lbl_sup_activo.configure(text=f"Supervisor: {nombre_sup}")
        self._cargar_todo_supervisor()

    # ============================================================ CHECADOR
    def _crear_checador(self):
        f = ctk.CTkFrame(self, fg_color="transparent")
        f.grid_columnconfigure(0, weight=1)
        f.grid_rowconfigure(2, weight=1)

        top = ctk.CTkFrame(f, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", pady=(4, 8))
        top.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            top, text="Registro de Asistencia",
            font=ctk.CTkFont(family="Segoe UI", size=26, weight="bold"),
            text_color=self.colores["morado_intenso"],
        ).grid(row=0, column=0, sticky="w")
        self.lbl_sucursal_chk = ctk.CTkLabel(
            top, text="Sucursal: Sin asignar",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            text_color=self.colores["violeta_brillante"],
        )
        self.lbl_sucursal_chk.grid(row=0, column=1, sticky="e")

        # Reloj
        caja_reloj = ctk.CTkFrame(f, corner_radius=18, fg_color=self.colores["rosa_pastel"])
        caja_reloj.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        self.lbl_reloj = ctk.CTkLabel(
            caja_reloj, text="00:00:00",
            font=ctk.CTkFont(family="Segoe UI", size=38, weight="bold"),
            text_color=self.colores["morado_intenso"],
        )
        self.lbl_reloj.pack(pady=(10, 0))
        self.lbl_fecha = ctk.CTkLabel(
            caja_reloj, text="",
            font=ctk.CTkFont(family="Segoe UI", size=14),
            text_color=self.colores["texto_secundario"],
        )
        self.lbl_fecha.pack(pady=(0, 10))

        # Centro: credenciales + 4 botones
        centro = ctk.CTkFrame(f, corner_radius=20, fg_color=self.colores["fondo_principal"])
        centro.grid(row=2, column=0, sticky="nsew", pady=(0, 12))
        centro.grid_columnconfigure(0, weight=1)

        creds = ctk.CTkFrame(centro, fg_color="transparent")
        creds.pack(pady=(18, 10))
        ctk.CTkLabel(creds, text="Tu PIN:", font=("Segoe UI", 18, "bold"), text_color=self.colores["texto_principal"]).grid(row=0, column=0, pady=(0, 4))
        self.chk_pin = ctk.CTkEntry(
            creds, width=340, height=52, corner_radius=12, border_width=2,
            font=("Segoe UI", 20), show="•", placeholder_text="Escribe tu PIN",
        )
        self.chk_pin.grid(row=1, column=0, padx=10, pady=4)
        self.chk_pin.bind("<KeyRelease>", self._actualizar_sugerencia)

        self.lbl_sugerencia = ctk.CTkLabel(
            centro, text="Te toca: Entrada",
            font=("Segoe UI", 13, "bold"), text_color=self.colores["violeta_brillante"],
        )
        self.lbl_sugerencia.pack(pady=(4, 10))

        grid_btns = ctk.CTkFrame(centro, fg_color="transparent")
        grid_btns.pack(fill="x", padx=28, pady=(0, 12))
        grid_btns.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="chk")

        self.botones_checada = {}
        colores_btn = {
            "ENTRADA": ("#146C2E", "#0E5222"),
            "SALIDA_COMIDA": ("#D9720F", "#B55C08"),
            "REGRESO_COMIDA": ("#1565C0", "#0F4E96"),
            "SALIDA": ("#C62828", "#A51F1F"),
        }
        self._iconos_checada = {}
        for i, (clave, texto) in enumerate(asi.TIPOS_CHECADA):
            c_fg, c_hv = colores_btn[clave]
            ic = ctk.CTkImage(light_image=_icono_boton_checada(clave, 40), size=(32, 32))
            self._iconos_checada[clave] = ic
            b = ctk.CTkButton(
                grid_btns, text=texto, image=ic, compound="left", height=64, corner_radius=16,
                fg_color=c_fg, hover_color=c_hv, text_color="#FFFFFF", border_width=0, border_color="#FFD54F",
                font=ctk.CTkFont(family="Segoe UI", size=19, weight="bold"),
                command=lambda t=clave: self._checar(t),
            )
            b.grid(row=0, column=i, padx=8, sticky="ew")
            self.botones_checada[clave] = b

        self.lbl_resultado = ctk.CTkLabel(
            centro, text="Escribe tu PIN y presiona el botón que te toca.",
            font=("Segoe UI", 17, "bold"), wraplength=850, text_color=self.colores["texto_secundario"],
        )
        self.lbl_resultado.pack(pady=(8, 16))

        # Pie del checador
        pie = ctk.CTkFrame(f, fg_color="transparent")
        pie.grid(row=3, column=0, sticky="ew")
        ctk.CTkButton(
            pie, text="Mis registros / Aclaración", height=40, width=220, corner_radius=12,
            fg_color=self.colores["blanco_tarjetas"], hover_color=self.colores["lila_claro"],
            text_color=self.colores["morado_intenso"], border_width=1, border_color=self.colores["lila_claro"],
            font=("Segoe UI", 13, "bold"),
            command=self._abrir_mis_registros,
        ).pack(side="left")

        ctk.CTkButton(
            pie, text="Supervisor / RRHH", height=40, width=180, corner_radius=12,
            fg_color=self.colores["violeta_brillante"], hover_color=self.colores["morado_intenso"],
            font=("Segoe UI", 13, "bold"),
            command=self._entrar_supervisor,
        ).pack(side="right")

        if self.cambiar_pin:
            self.btn_cambiar_pin = ctk.CTkButton(
                pie, text="Cambiar mi PIN", height=40, width=190, corner_radius=12,
                fg_color="#D97818", hover_color="#B8610F", text_color="#FFFFFF",
                font=("Segoe UI", 15, "bold"), command=self.cambiar_pin,
            )
            self.btn_cambiar_pin.pack(side="left", padx=12)

        self._actualizar_sugerencia()
        return f

    def _tick_reloj(self):
        ahora = datetime.now()
        self.lbl_reloj.configure(text=ahora.strftime("%H:%M:%S"))
        self.lbl_fecha.configure(text=ahora.strftime("%d/%m/%Y"))
        self.after(1000, self._tick_reloj)

    def _actualizar_sugerencia(self, _e=None):
        sug = "ENTRADA"
        pin = self.chk_pin.get().strip()
        if pin:
            try:
                emp = asi.empleado_por_pin(pin)
                sug = asi.sugerir_siguiente_checada(emp["numero_empleado"])
            except Exception:
                sug = "ENTRADA"
        self.lbl_sugerencia.configure(text=f"Te toca: {asi.ETIQUETAS_TIPO.get(sug, 'Entrada')}")
        for k, b in self.botones_checada.items():
            b.configure(border_width=4 if (pin and k == sug) else 0)

    def _checar(self, tipo):
        pin = self.chk_pin.get().strip()
        self.chk_pin.delete(0, "end")
        if not pin:
            self.lbl_resultado.configure(text="Escribe tu PIN.", text_color="#C62828")
            self._actualizar_sugerencia()
            return
        try:
            emp = asi.empleado_por_pin(pin)
            reg = asi.registrar_checada(emp["numero_empleado"], pin, tipo)
        except Exception as ex:
            self.lbl_resultado.configure(text=str(ex), text_color="#C62828")
            self._actualizar_sugerencia()
            return
        etiq = asi.ETIQUETAS_TIPO[tipo]
        texto = f"✓ {reg['nombre_empleado']} — {etiq} registrada a las {reg['hora']} ({reg['sucursal']})"
        propia = str(emp.get("sucursal") or "").strip()
        aqui = str(reg.get("sucursal") or "").strip()
        if propia and aqui and propia != aqui and propia != "Sin sucursal":
            texto = f"✓ {reg['nombre_empleado']} — {etiq} registrada. Registrado en {aqui} (tu sucursal es {propia})"
        self.lbl_resultado.configure(text=texto, text_color="#146C2E")
        if emp.get("pin_temporal") and self.cambiar_pin:
            numero = emp["numero_empleado"]
            self.after(200, lambda n=numero: self.cambiar_pin(n, True))
        sig = asi.sugerir_siguiente_checada(emp["numero_empleado"])
        self.lbl_sugerencia.configure(text=f"Siguiente: {asi.ETIQUETAS_TIPO.get(sig, 'Entrada')}")
        for b in self.botones_checada.values():
            b.configure(border_width=0)

    def _abrir_mis_registros(self):
        win = ctk.CTkToplevel(self)
        win.title("Mis registros / Aclaración")
        win.geometry("680x480")
        win.transient(self.winfo_toplevel())

        top = ctk.CTkFrame(win, fg_color="transparent")
        top.pack(fill="x", padx=20, pady=(14, 8))
        ctk.CTkLabel(top, text="Núm. empleado:", font=("Segoe UI", 12, "bold")).pack(side="left", padx=(0, 4))
        e_num = ctk.CTkEntry(top, width=110)

        e_num.pack(side="left", padx=(0, 10))
        ctk.CTkLabel(top, text="PIN:", font=("Segoe UI", 12, "bold")).pack(side="left", padx=(0, 4))
        e_pin = ctk.CTkEntry(top, width=110, show="*")
        e_pin.pack(side="left", padx=(0, 10))

        lbl_emp = ctk.CTkLabel(win, text="Ingresa tu número y PIN para ver tus checadas.", font=("Segoe UI", 12), text_color="#546E7A")
        lbl_emp.pack(anchor="w", padx=20, pady=(0, 6))

        wrap = ctk.CTkFrame(win, fg_color="#FFFFFF")
        wrap.pack(fill="both", expand=True, padx=20, pady=4)
        tabla = ttk.Treeview(wrap, columns=("id", "fecha", "hora", "tipo", "suc", "met"), show="headings", height=8)
        for c, t, an in (("id", "#", 45), ("fecha", "Fecha", 95), ("hora", "Hora", 80), ("tipo", "Tipo", 130), ("suc", "Sucursal", 130), ("met", "Método", 90)):
            tabla.heading(c, text=t)
            tabla.column(c, width=an, anchor="center")
        tabla.pack(fill="both", expand=True, padx=6, pady=6)

        estado_auth = {"num": None, "pin": None}

        def consultar():
            n, p = e_num.get().strip(), e_pin.get().strip()
            try:
                emp = asi.autenticar_empleado(n, p)
            except Exception as ex:
                messagebox.showwarning("Acceso", str(ex), parent=win)
                return
            estado_auth["num"] = n
            estado_auth["pin"] = p
            lbl_emp.configure(text=f"Empleado: {emp['nombre']} (CURP: {emp['curp']})", text_color="#1B5E20")
            for item in tabla.get_children():
                tabla.delete(item)
            for r in asi.listar_checadas(numero_empleado=n, limite=60):
                tabla.insert("", "end", iid=str(r["id"]), values=(r["id"], r["fecha"], r["hora"], asi.ETIQUETAS_TIPO.get(r["tipo"], r["tipo"]), r["sucursal"], r["metodo"]))

        ctk.CTkButton(top, text="Ver mis registros", width=140, fg_color="#2E7D32", hover_color="#1B5E20", command=consultar).pack(side="left")

        # Solicitar aclaración
        acl = ctk.CTkFrame(win, fg_color=self.colores["fondo_principal"], corner_radius=12)
        acl.pack(fill="x", padx=20, pady=(6, 14))
        ctk.CTkLabel(acl, text="Pedir aclaración por escrito:", font=("Segoe UI", 12, "bold")).grid(row=0, column=0, columnspan=3, sticky="w", padx=12, pady=(8, 4))
        e_fecha = ctk.CTkEntry(acl, width=105)
        e_fecha.insert(0, datetime.now().strftime("%Y-%m-%d"))
        e_fecha.grid(row=1, column=0, padx=(12, 6), pady=(0, 10))
        e_msg = ctk.CTkEntry(acl, width=370, placeholder_text="Explica qué ocurrió (ej. olvidé checar salida a comida)")
        e_msg.grid(row=1, column=1, padx=6, pady=(0, 10), sticky="ew")
        acl.grid_columnconfigure(1, weight=1)

        def enviar_acl():
            if not estado_auth["num"]:
                messagebox.showinfo("Primero consulta", "Ingresa tu número y PIN y presiona 'Ver mis registros'.", parent=win)
                return
            sel = tabla.selection()
            cid = int(sel[0]) if sel else None
            try:
                asi.crear_aclaracion(estado_auth["num"], estado_auth["pin"], e_fecha.get(), e_msg.get(), checada_id=cid)
            except Exception as ex:
                messagebox.showwarning("Aclaración", str(ex), parent=win)
                return
            e_msg.delete(0, "end")
            messagebox.showinfo("Registrada", "Tu solicitud de aclaración quedó guardada.", parent=win)

        ctk.CTkButton(acl, text="Enviar", width=95, fg_color="#00897B", command=enviar_acl).grid(row=1, column=2, padx=(6, 12), pady=(0, 10))
        win.after(120, lambda: (win.lift(), win.focus_force()))

    def _entrar_supervisor(self):
        ok, nombre = sup.pedir_clave_supervisor(self.winfo_toplevel(), titulo="Panel Supervisor / RRHH")
        if ok:
            self.mostrar_supervisor(nombre)

    # ==================================================== PANEL SUPERVISOR
    def _crear_panel_supervisor(self):
        f = ctk.CTkFrame(self, fg_color="transparent")
        f.grid_columnconfigure(0, weight=1)
        f.grid_rowconfigure(1, weight=1)

        barra = ctk.CTkFrame(f, fg_color="transparent")
        barra.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        ctk.CTkButton(
            barra, text="← Volver al Checador", width=170, height=32,
            fg_color=self.colores["lila_claro"], hover_color=self.colores["lavanda_medio"],
            text_color=self.colores["morado_intenso"], font=("Segoe UI", 13, "bold"),
            command=self.mostrar_checador,
        ).pack(side="left")
        ctk.CTkLabel(
            barra, text="Asistencia — Supervisor / RRHH",
            font=("Segoe UI", 19, "bold"), text_color=self.colores["morado_intenso"],
        ).pack(side="left", padx=14)
        self.lbl_sup_activo = ctk.CTkLabel(barra, text="", font=("Segoe UI", 12), text_color=self.colores["texto_secundario"])
        self.lbl_sup_activo.pack(side="right")

        self.tabs = ctk.CTkTabview(f, segmented_button_selected_color="#2E7D32", segmented_button_selected_hover_color="#1B5E20")
        self.tabs.grid(row=1, column=0, sticky="nsew")
        t_emp = self.tabs.add("Empleados")
        t_inc = self.tabs.add("Incidencias y Aclaraciones")
        t_rep = self.tabs.add("Reportes e Integridad")
        t_cfg = self.tabs.add("Configuración")

        self._armar_tab_empleados(t_emp)
        self._armar_tab_incidencias(t_inc)
        self._armar_tab_reportes(t_rep)
        self._armar_tab_config(t_cfg)
        return f

    # ---- Tab Empleados ----
    def _armar_tab_empleados(self, tab):
        tab.grid_columnconfigure(0, weight=4)
        tab.grid_columnconfigure(1, weight=6)
        tab.grid_rowconfigure(0, weight=1)

        form = ctk.CTkScrollableFrame(tab, fg_color=self.colores["fondo_principal"], corner_radius=14)
        form.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=4)
        self.lbl_titulo_emp = ctk.CTkLabel(form, text="Alta / actualización de empleado", font=("Segoe UI", 15, "bold"), text_color="#1B5E20")
        self.lbl_titulo_emp.pack(anchor="w", padx=12, pady=(8, 6))
        self.lbl_rrhh = ctk.CTkLabel(
            form, text="Los datos de empleados vienen de RRHH (nube). Aquí solo puedes crear o cambiar el PIN.",
            font=("Segoe UI", 12), text_color="#4A5546", wraplength=300, justify="left")

        def campo(lbl, ph="", show=None):
            ctk.CTkLabel(form, text=lbl, font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=12)
            e = ctk.CTkEntry(form, placeholder_text=ph, show=show) if show else ctk.CTkEntry(form, placeholder_text=ph)
            e.pack(fill="x", padx=12, pady=(1, 6))
            return e

        self.e_num = campo("Número de empleado:", "Ej. 101")
        self.e_nom = campo("Nombre completo:", "Nombre y apellidos")
        self.e_curp = campo("CURP (llave RRHH):", "18 caracteres")
        self.e_puesto = campo("Puesto:", "Ej. Cajero, Bodega")

        ctk.CTkLabel(form, text="Sucursal:", font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=12)
        self.e_suc = ctk.CTkComboBox(form, values=[""])
        self.e_suc.pack(fill="x", padx=12, pady=(1, 6))

        ctk.CTkLabel(form, text="Turno:", font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=12)
        self.e_turno = ctk.CTkComboBox(form, values=["Sin turno"])
        self.e_turno.pack(fill="x", padx=12, pady=(1, 6))

        self.e_pin = campo("PIN (inicial o para cambiarlo):", "Mínimo 6 dígitos", show="*")

        btns = ctk.CTkFrame(form, fg_color="transparent")
        btns.pack(fill="x", padx=12, pady=8)
        self.btn_guardar_emp = ctk.CTkButton(btns, text="Guardar empleado", fg_color="#2E7D32", hover_color="#1B5E20", command=self._guardar_empleado)
        self.btn_guardar_emp.pack(side="left", expand=True, fill="x", padx=(0, 4))
        self.btn_baja_emp = ctk.CTkButton(btns, text="Dar de baja", fg_color="#C62828", hover_color="#A51F1F", command=self._baja_empleado)
        self.btn_baja_emp.pack(side="left", expand=True, fill="x", padx=(4, 0))

        # Lista
        der = ctk.CTkFrame(tab, fg_color="#FFFFFF", corner_radius=14)
        der.grid(row=0, column=1, sticky="nsew", padx=(8, 0), pady=4)
        der.grid_columnconfigure(0, weight=1)
        der.grid_rowconfigure(0, weight=1)
        self.tb_emp = ttk.Treeview(der, columns=("num", "nom", "curp", "puesto", "suc", "turno", "est"), show="headings")
        for c, t, an in (("num", "Núm.", 55), ("nom", "Nombre", 155), ("curp", "CURP", 140), ("puesto", "Puesto", 95), ("suc", "Sucursal", 95), ("turno", "Turno", 85), ("est", "Estado", 60)):
            self.tb_emp.heading(c, text=t)
            self.tb_emp.column(c, width=an, anchor="w" if c in ("nom", "puesto", "suc") else "center")
        self.tb_emp.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
        self.tb_emp.bind("<<TreeviewSelect>>", self._cargar_empleado_form)

    def _aplicar_modo_empleados(self):
        """Si los empleados vienen de la nube, los datos son de solo lectura; solo se cambia el PIN."""
        from logica import sincronizacion as sinc
        try:
            nube = sinc.empleados_desde_nube()
        except Exception:
            nube = False
        self._empleados_nube = nube
        estado = "readonly" if nube else "normal"
        for w in (self.e_num, self.e_nom, self.e_curp, self.e_puesto, self.e_suc, self.e_turno):
            try:
                w.configure(state=estado)
            except Exception:
                pass
        if nube:
            self.lbl_titulo_emp.configure(text="Empleados (datos de RRHH)")
            self.lbl_rrhh.pack(anchor="w", padx=12, pady=(0, 6))
            self.btn_guardar_emp.configure(text="Guardar PIN")
            self.btn_baja_emp.configure(state="disabled")
        else:
            self.lbl_titulo_emp.configure(text="Alta / actualización de empleado")
            self.lbl_rrhh.pack_forget()
            self.btn_guardar_emp.configure(text="Guardar empleado")
            self.btn_baja_emp.configure(state="normal")

    def _guardar_empleado(self):
        if getattr(self, "_empleados_nube", False):
            num = self.e_num.get().strip()
            pin = self.e_pin.get().strip()
            if not num:
                messagebox.showinfo("PIN", "Selecciona un empleado de la lista.", parent=self)
                return
            if not pin:
                messagebox.showinfo("PIN", "Escribe el PIN nuevo.", parent=self)
                return
            try:
                asi.cambiar_pin_empleado(num, pin)
            except Exception as ex:
                messagebox.showwarning("PIN", str(ex), parent=self)
                return
            self.e_pin.delete(0, "end")
            try:
                from logica import sincronizacion as sinc
                sinc.sincronizar_pronto()
            except Exception:
                pass
            messagebox.showinfo("PIN", "PIN guardado. Se subirá a la nube en cuanto haya conexión.", parent=self)
            return
        turno_id = self._mapa_turnos.get(self.e_turno.get())
        try:
            asi.guardar_empleado(
                numero_empleado=self.e_num.get(),
                nombre=self.e_nom.get(),
                curp=self.e_curp.get(),
                puesto=self.e_puesto.get(),
                sucursal=self.e_suc.get(),
                turno_id=turno_id,
                pin=self.e_pin.get(),
                activo=1,
            )
        except Exception as ex:
            messagebox.showwarning("Empleado", str(ex), parent=self)
            return
        self.e_pin.delete(0, "end")
        self._cargar_todo_supervisor()
        messagebox.showinfo("Guardado", "Empleado guardado correctamente.", parent=self)

    def _baja_empleado(self):
        num = self.e_num.get().strip()
        if not num:
            messagebox.showinfo("Baja", "Selecciona un empleado de la lista.", parent=self)
            return
        if not messagebox.askyesno("Confirmar baja", f"¿Dar de baja al empleado #{num}? (No se borra su historial)", parent=self):
            return
        asi.dar_de_baja_empleado(num)
        self._cargar_todo_supervisor()

    def _cargar_empleado_form(self, _e=None):
        sel = self.tb_emp.selection()
        if not sel:
            return
        vals = self.tb_emp.item(sel[0], "values")
        for ent, val in ((self.e_num, vals[0]), (self.e_nom, vals[1]), (self.e_curp, vals[2]), (self.e_puesto, vals[3])):
            ent.delete(0, "end")
            ent.insert(0, val)
        self.e_suc.set(vals[4])
        self.e_turno.set(vals[5] or "Sin turno")
        self.e_pin.delete(0, "end")

    # ---- Tab Incidencias y Aclaraciones ----
    def _armar_tab_incidencias(self, tab):
        tab.grid_columnconfigure((0, 1), weight=1)
        tab.grid_rowconfigure(1, weight=1)

        # Izquierda arriba: Incidencia / corrección
        c1 = ctk.CTkFrame(tab, fg_color=self.colores["fondo_principal"], corner_radius=14)
        c1.grid(row=0, column=0, sticky="nsew", padx=(0, 6), pady=(4, 6))
        ctk.CTkLabel(c1, text="Registrar incidencia / corrección", font=("Segoe UI", 14, "bold"), text_color="#1B5E20").grid(row=0, column=0, columnspan=2, sticky="w", padx=12, pady=(8, 4))
        self.inc_emp = ctk.CTkComboBox(c1, values=[""], width=190)
        self.inc_emp.grid(row=1, column=0, padx=12, pady=3, sticky="ew")
        self.inc_fecha = ctk.CTkEntry(c1, width=110)
        self.inc_fecha.insert(0, datetime.now().strftime("%Y-%m-%d"))
        self.inc_fecha.grid(row=1, column=1, padx=(0, 12), pady=3, sticky="ew")
        self.inc_tipo = ctk.CTkComboBox(c1, values=asi.TIPOS_INCIDENCIA)
        self.inc_tipo.set(asi.TIPOS_INCIDENCIA[0])
        self.inc_tipo.grid(row=2, column=0, padx=12, pady=3, sticky="ew")
        self.inc_motivo = ctk.CTkEntry(c1, placeholder_text="Por qué / detalle")
        self.inc_motivo.grid(row=2, column=1, padx=(0, 12), pady=3, sticky="ew")
        ctk.CTkButton(c1, text="Guardar incidencia", height=32, fg_color="#2E7D32", command=self._guardar_incidencia).grid(row=3, column=0, columnspan=2, padx=12, pady=(6, 10), sticky="ew")
        c1.grid_columnconfigure((0, 1), weight=1)

        # Derecha arriba: Registro alternativo por falla
        c2 = ctk.CTkFrame(tab, fg_color=self.colores["fondo_principal"], corner_radius=14)
        c2.grid(row=0, column=1, sticky="nsew", padx=(6, 0), pady=(4, 6))
        ctk.CTkLabel(c2, text="Registro alternativo (falla de luz o PC)", font=("Segoe UI", 14, "bold"), text_color="#1B5E20").grid(row=0, column=0, columnspan=3, sticky="w", padx=12, pady=(8, 4))
        self.alt_emp = ctk.CTkComboBox(c2, values=[""])
        self.alt_emp.grid(row=1, column=0, padx=(12, 4), pady=3, sticky="ew")
        self.alt_fecha = ctk.CTkEntry(c2, width=100)
        self.alt_fecha.insert(0, datetime.now().strftime("%Y-%m-%d"))
        self.alt_fecha.grid(row=1, column=1, padx=4, pady=3, sticky="ew")
        self.alt_hora = ctk.CTkEntry(c2, width=75)
        self.alt_hora.insert(0, "08:00")
        self.alt_hora.grid(row=1, column=2, padx=(4, 12), pady=3, sticky="ew")
        self.alt_tipo = ctk.CTkComboBox(c2, values=[t[1] for t in asi.TIPOS_CHECADA])
        self.alt_tipo.set("Entrada")
        self.alt_tipo.grid(row=2, column=0, padx=(12, 4), pady=3, sticky="ew")
        self.alt_motivo = ctk.CTkEntry(c2, placeholder_text="Motivo de la falla")
        self.alt_motivo.grid(row=2, column=1, columnspan=2, padx=(4, 12), pady=3, sticky="ew")
        ctk.CTkButton(c2, text="Guardar registro alternativo", height=32, fg_color="#00897B", command=self._guardar_alternativo).grid(row=3, column=0, columnspan=3, padx=12, pady=(6, 10), sticky="ew")
        c2.grid_columnconfigure((0, 1, 2), weight=1)

        # Abajo: Aclaraciones de empleados
        ab = ctk.CTkFrame(tab, fg_color="#FFFFFF", corner_radius=14)
        ab.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(4, 2))
        ab.grid_columnconfigure(0, weight=1)
        ab.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(ab, text="Aclaraciones solicitadas por empleados", font=("Segoe UI", 14, "bold"), text_color="#1B5E20").grid(row=0, column=0, sticky="w", padx=12, pady=(8, 4))
        self.tb_acl = ttk.Treeview(ab, columns=("id", "fecha", "emp", "msg", "est", "resp"), show="headings", height=6)
        for c, t, an in (("id", "#", 40), ("fecha", "Fecha afec.", 90), ("emp", "Empleado", 140), ("msg", "Aclaración", 240), ("est", "Estado", 85), ("resp", "Respuesta", 220)):
            self.tb_acl.heading(c, text=t)
            self.tb_acl.column(c, width=an, anchor="w" if c in ("emp", "msg", "resp") else "center")
        self.tb_acl.grid(row=1, column=0, sticky="nsew", padx=10, pady=4)
        pie = ctk.CTkFrame(ab, fg_color="transparent")
        pie.grid(row=2, column=0, sticky="ew", padx=10, pady=(4, 8))
        self.acl_resp = ctk.CTkEntry(pie, placeholder_text="Escribe la respuesta para la aclaración seleccionada...")
        self.acl_resp.pack(side="left", fill="x", expand=True, padx=(0, 8))
        ctk.CTkButton(pie, text="Responder aclaración", width=165, fg_color="#2E7D32", command=self._responder_acl).pack(side="right")

    def _num_desde_combo(self, txt):
        return txt.split(" - ")[0].strip() if " - " in txt else txt.strip()

    def _guardar_incidencia(self):
        try:
            asi.registrar_incidencia(
                numero_empleado=self._num_desde_combo(self.inc_emp.get()),
                fecha_afectada=self.inc_fecha.get(),
                tipo_incidencia=self.inc_tipo.get(),
                quien=self.supervisor_activo or "Supervisor",
                motivo=self.inc_motivo.get(),
            )
        except Exception as ex:
            messagebox.showwarning("Incidencia", str(ex), parent=self)
            return
        self.inc_motivo.delete(0, "end")
        messagebox.showinfo("Guardada", "Incidencia registrada aparte (sin modificar checadas).", parent=self)

    def _guardar_alternativo(self):
        inv = {et: cl for cl, et in asi.TIPOS_CHECADA}
        try:
            asi.registrar_checada_alternativa(
                numero_empleado=self._num_desde_combo(self.alt_emp.get()),
                fecha=self.alt_fecha.get(),
                hora=self.alt_hora.get(),
                tipo=inv.get(self.alt_tipo.get(), "ENTRADA"),
                motivo=self.alt_motivo.get(),
                registrado_por=self.supervisor_activo or "Supervisor",
            )
        except Exception as ex:
            messagebox.showwarning("Registro alternativo", str(ex), parent=self)
            return
        self.alt_motivo.delete(0, "end")
        messagebox.showinfo("Guardado", "Registro alternativo guardado y encadenado.", parent=self)

    def _responder_acl(self):
        sel = self.tb_acl.selection()
        if not sel:
            messagebox.showinfo("Aclaración", "Selecciona una aclaración de la tabla.", parent=self)
            return
        try:
            asi.responder_aclaracion(int(sel[0]), self.acl_resp.get(), self.supervisor_activo or "Supervisor")
        except Exception as ex:
            messagebox.showwarning("Respuesta", str(ex), parent=self)
            return
        self.acl_resp.delete(0, "end")
        self._cargar_todo_supervisor()

    # ---- Tab Reportes e Integridad ----
    def _armar_tab_reportes(self, tab):
        tab.grid_columnconfigure(0, weight=1)
        tab.grid_rowconfigure(1, weight=1)

        bar = ctk.CTkFrame(tab, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="ew", pady=(4, 6))
        hoy = datetime.now().date()
        hace_14 = (hoy - timedelta(days=14)).isoformat()

        ctk.CTkLabel(bar, text="Desde:", font=("Segoe UI", 12)).pack(side="left", padx=(0, 3))
        self.r_ini = ctk.CTkEntry(bar, width=100)
        self.r_ini.insert(0, hace_14)
        self.r_ini.pack(side="left", padx=(0, 6))

        ctk.CTkLabel(bar, text="Hasta:", font=("Segoe UI", 12)).pack(side="left", padx=(0, 3))
        self.r_fin = ctk.CTkEntry(bar, width=100)
        self.r_fin.insert(0, hoy.isoformat())
        self.r_fin.pack(side="left", padx=(0, 6))

        self.r_emp = ctk.CTkComboBox(bar, values=["Todos"], width=155)
        self.r_emp.set("Todos")
        self.r_emp.pack(side="left", padx=(0, 6))

        self.r_suc = ctk.CTkComboBox(bar, values=["Todas"], width=130)
        self.r_suc.set("Todas")
        self.r_suc.pack(side="left", padx=(0, 6))

        ctk.CTkButton(bar, text="Generar reporte", width=125, fg_color="#2E7D32", command=self._generar_reporte).pack(side="left", padx=(0, 6))
        ctk.CTkButton(bar, text="Verificar integridad", width=145, fg_color="#1565C0", hover_color="#0F4E96", command=self._verificar_integridad).pack(side="right")

        wrap = ctk.CTkFrame(tab, fg_color="#FFFFFF", corner_radius=12)
        wrap.grid(row=1, column=0, sticky="nsew", pady=4)
        wrap.grid_columnconfigure(0, weight=1)
        wrap.grid_rowconfigure(0, weight=1)
        cols = ("fecha", "num", "nom", "ent", "scom", "rcom", "sal", "ord", "ext", "est", "inc")
        self.tb_rep = ttk.Treeview(wrap, columns=cols, show="headings")
        for c, t, an in (
            ("fecha", "Fecha", 88), ("num", "Núm.", 55), ("nom", "Nombre", 155),
            ("ent", "Entrada", 60), ("scom", "S.Com", 55), ("rcom", "R.Com", 55), ("sal", "Salida", 60),
            ("ord", "H.Ord", 52), ("ext", "H.Ext", 52), ("est", "Estado", 110), ("inc", "Incidencia", 125),
        ):
            self.tb_rep.heading(c, text=t)
            self.tb_rep.column(c, width=an, anchor="w" if c in ("nom", "inc") else "center")
        self.tb_rep.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)

        pie = ctk.CTkFrame(tab, fg_color="transparent")
        pie.grid(row=2, column=0, sticky="ew", pady=(4, 4))
        self.lbl_resumen_rep = ctk.CTkLabel(pie, text="Presiona 'Generar reporte' para calcular horas, retardos y faltas.", font=("Segoe UI", 12), text_color="#546E7A")
        self.lbl_resumen_rep.pack(side="left")

        ctk.CTkButton(pie, text="PDF", width=70, fg_color="#C62828", hover_color="#A51F1F", command=lambda: self._exportar_rep("pdf")).pack(side="right", padx=4)
        ctk.CTkButton(pie, text="JSON", width=70, fg_color="#6A1B9A", hover_color="#53147A", command=lambda: self._exportar_rep("json")).pack(side="right", padx=4)
        ctk.CTkButton(pie, text="CSV", width=70, fg_color="#00897B", hover_color="#00695C", command=lambda: self._exportar_rep("csv")).pack(side="right", padx=4)

    def _generar_reporte(self):
        emp_v = self.r_emp.get()
        num = None if emp_v == "Todos" else self._num_desde_combo(emp_v)
        suc = None if self.r_suc.get() == "Todas" else self.r_suc.get()
        try:
            rep = asi.generar_reporte(self.r_ini.get(), self.r_fin.get(), numero_empleado=num, sucursal=suc)
        except Exception as ex:
            messagebox.showwarning("Reporte", str(ex), parent=self)
            return
        self.ultimo_reporte = rep
        for item in self.tb_rep.get_children():
            self.tb_rep.delete(item)
        for r in rep["detalle"]:
            self.tb_rep.insert("", "end", values=(
                r["fecha"], r["numero_empleado"], r["nombre"],
                r["entrada"], r["salida_comida"], r["regreso_comida"], r["salida"],
                r["horas_ordinarias"], r["horas_extra"], r["estado"], r["incidencias"],
            ))
        t_ord = round(sum(x["horas_ordinarias"] for x in rep["resumen"]), 2)
        t_ext = round(sum(x["horas_extra"] for x in rep["resumen"]), 2)
        t_ret = sum(x["retardos"] for x in rep["resumen"])
        t_fal = sum(x["faltas"] for x in rep["resumen"])
        self.lbl_resumen_rep.configure(
            text=f"Total — H. ordinarias: {t_ord}  |  H. extra: {t_ext}  |  Retardos: {t_ret}  |  Faltas: {t_fal}",
            text_color="#1B5E20",
        )

    def _exportar_rep(self, fmt):
        if not self.ultimo_reporte:
            self._generar_reporte()
        if not self.ultimo_reporte:
            return
        ext = "." + fmt
        ruta = filedialog.asksaveasfilename(
            parent=self, defaultextension=ext,
            initialfile=f"reporte_asistencia_{datetime.now().strftime('%Y%m%d')}{ext}",
            filetypes=[(fmt.upper(), f"*{ext}")],
        )
        if not ruta:
            return
        try:
            if fmt == "csv":
                asi.exportar_reporte_csv(ruta, self.ultimo_reporte)
            elif fmt == "json":
                asi.exportar_reporte_json(ruta, self.ultimo_reporte)
            elif fmt == "pdf":
                reporte_pdf.exportar_reporte_pdf(ruta, self.ultimo_reporte)
            messagebox.showinfo("Exportado", f"Reporte {fmt.upper()} guardado en:\n{ruta}", parent=self)
        except Exception as ex:
            messagebox.showerror("Error", str(ex), parent=self)

    def _verificar_integridad(self):
        res = asi.verificar_integridad()
        if res["ok"]:
            messagebox.showinfo(
                "Integridad verificada",
                f"✓ Todos los registros están intactos.\n\n"
                f"Checadas verificadas: {res['total_checadas']}\n"
                f"Correcciones verificadas: {res['total_correcciones']}",
                parent=self,
            )
        else:
            messagebox.showerror(
                "Alerta de integridad",
                "Se detectaron alteraciones en los registros:\n\n" + "\n".join(res["errores"][:12]),
                parent=self,
            )

    # ---- Tab Configuración ----
    def _armar_tab_config(self, tab):
        sc = ctk.CTkScrollableFrame(tab, fg_color="transparent")
        sc.pack(fill="both", expand=True)
        sc.grid_columnconfigure((0, 1), weight=1)

        # Empresa y sucursal de esta PC
        f1 = ctk.CTkFrame(sc, fg_color=self.colores["fondo_principal"], corner_radius=14)
        f1.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=6)
        ctk.CTkLabel(f1, text="Datos de la empresa y esta PC", font=("Segoe UI", 14, "bold"), text_color="#1B5E20").pack(anchor="w", padx=12, pady=(10, 6))
        self.cfg_razon = self._campo(f1, "Razón social:")
        self.cfg_rfc = self._campo(f1, "RFC:")
        self.cfg_rp = self._campo(f1, "Registro patronal:")
        ctk.CTkLabel(f1, text="Sucursal de esta PC:", font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=12)
        self.cfg_suc_pc = ctk.CTkComboBox(f1, values=[""])
        self.cfg_suc_pc.pack(fill="x", padx=12, pady=(1, 8))
        ctk.CTkLabel(f1, text="Sucursal en la nube (clave):", font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=12)
        self.cfg_suc_clave = ctk.CTkComboBox(f1, values=["(sin elegir)"] + [f"T{i:02d}" for i in range(1, 13)] + ["B01"])
        self.cfg_suc_clave.pack(fill="x", padx=12, pady=(1, 8))
        ctk.CTkButton(f1, text="Guardar empresa y sucursal", fg_color="#2E7D32", command=self._guardar_empresa).pack(fill="x", padx=12, pady=(0, 12))

        # Tolerancias
        f2 = ctk.CTkFrame(sc, fg_color=self.colores["fondo_principal"], corner_radius=14)
        f2.grid(row=0, column=1, sticky="nsew", padx=(8, 0), pady=6)
        ctk.CTkLabel(f2, text="Tolerancias (solo afectan cálculos)", font=("Segoe UI", 14, "bold"), text_color="#1B5E20").pack(anchor="w", padx=12, pady=(10, 6))
        self.cfg_gracia = self._campo(f2, "Minutos de gracia:")
        self.cfg_ret_m = self._campo(f2, "Límite retardo mayor (min):")
        self.cfg_falta = self._campo(f2, "Falta después de (min):")
        self.cfg_jornada = self._campo(f2, "Horas de jornada ordinaria:")
        self.cfg_min_ext = self._campo(f2, "Mínimo para contar horas extra (min):")
        self.cfg_regla_ext = self._campo(f2, "Regla de horas extra:")
        ctk.CTkButton(f2, text="Guardar tolerancias", fg_color="#2E7D32", command=self._guardar_tolerancias).pack(fill="x", padx=12, pady=(4, 12))

        # Sucursales
        f3 = ctk.CTkFrame(sc, fg_color=self.colores["fondo_principal"], corner_radius=14)
        f3.grid(row=1, column=0, sticky="nsew", padx=(0, 8), pady=6)
        ctk.CTkLabel(f3, text="Catálogo de sucursales (tiendas y bodega)", font=("Segoe UI", 14, "bold"), text_color="#1B5E20").pack(anchor="w", padx=12, pady=(10, 4))
        row_s = ctk.CTkFrame(f3, fg_color="transparent")
        row_s.pack(fill="x", padx=12, pady=4)
        self.suc_nom = ctk.CTkEntry(row_s, placeholder_text="Nombre sucursal")
        self.suc_nom.pack(side="left", fill="x", expand=True, padx=(0, 4))
        self.suc_tipo = ctk.CTkComboBox(row_s, values=["Tienda", "Bodega"], width=95)
        self.suc_tipo.set("Tienda")
        self.suc_tipo.pack(side="left", padx=(0, 4))
        ctk.CTkButton(row_s, text="Agregar", width=75, fg_color="#2E7D32", command=self._agregar_sucursal).pack(side="left")
        self.lbl_lista_suc = ctk.CTkLabel(f3, text="(Catálogo vacío)", font=("Segoe UI", 12), justify="left", wraplength=380)
        self.lbl_lista_suc.pack(anchor="w", padx=12, pady=(4, 10))

        # Turnos
        f4 = ctk.CTkFrame(sc, fg_color=self.colores["fondo_principal"], corner_radius=14)
        f4.grid(row=1, column=1, sticky="nsew", padx=(8, 0), pady=6)
        ctk.CTkLabel(f4, text="Catálogo de turnos", font=("Segoe UI", 14, "bold"), text_color="#1B5E20").pack(anchor="w", padx=12, pady=(10, 4))
        self.t_nom = self._campo(f4, "Nombre del turno:", "Ej. Matutino")
        row_t = ctk.CTkFrame(f4, fg_color="transparent")
        row_t.pack(fill="x", padx=12, pady=2)
        self.t_ent = ctk.CTkEntry(row_t, width=85, placeholder_text="08:00")
        self.t_ent.pack(side="left", padx=(0, 4))
        self.t_sal = ctk.CTkEntry(row_t, width=85, placeholder_text="17:00")
        self.t_sal.pack(side="left", padx=(0, 4))
        self.t_com = ctk.CTkEntry(row_t, width=70, placeholder_text="60 min")
        self.t_com.pack(side="left", padx=(0, 4))
        self.t_dias = ctk.CTkEntry(row_t, placeholder_text="Lun,Mar,Mie,Jue,Vie,Sab")
        self.t_dias.pack(side="left", fill="x", expand=True)
        ctk.CTkButton(f4, text="Guardar turno", fg_color="#2E7D32", command=self._agregar_turno).pack(fill="x", padx=12, pady=(6, 4))
        self.lbl_lista_turnos = ctk.CTkLabel(f4, text="(Sin turnos)", font=("Segoe UI", 12), justify="left", wraplength=380)
        self.lbl_lista_turnos.pack(anchor="w", padx=12, pady=(2, 10))

    def _campo(self, padre, lbl, ph=""):
        ctk.CTkLabel(padre, text=lbl, font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=12)
        e = ctk.CTkEntry(padre, placeholder_text=ph)
        e.pack(fill="x", padx=12, pady=(1, 5))
        return e

    def _guardar_empresa(self):
        asi.guardar_config({
            "razon_social": self.cfg_razon.get(),
            "rfc": self.cfg_rfc.get(),
            "registro_patronal": self.cfg_rp.get(),
            "sucursal_pc": self.cfg_suc_pc.get(),
        })
        try:
            from logica import sincronizacion as sinc
            clave = self.cfg_suc_clave.get().strip()
            sinc.guardar_sucursal_clave("" if clave.startswith("(") else clave)
        except Exception as ex:
            messagebox.showwarning("Sucursal en la nube", str(ex), parent=self)
            return
        self.refrescar()
        messagebox.showinfo("Guardado", "Datos de empresa y sucursal guardados.", parent=self)

    def _guardar_tolerancias(self):
        asi.guardar_config({
            "minutos_gracia": self.cfg_gracia.get(),
            "limite_retardo_mayor": self.cfg_ret_m.get(),
            "falta_despues_de": self.cfg_falta.get(),
            "horas_jornada_ordinaria": self.cfg_jornada.get(),
            "minutos_min_extra": self.cfg_min_ext.get(),
            "regla_horas_extra": self.cfg_regla_ext.get(),
        })
        messagebox.showinfo("Guardado", "Tolerancias actualizadas (las checadas guardadas no se modifican).", parent=self)

    def _agregar_sucursal(self):
        try:
            asi.guardar_sucursal(self.suc_nom.get(), self.suc_tipo.get(), 1)
        except Exception as ex:
            messagebox.showwarning("Sucursal", str(ex), parent=self)
            return
        self.suc_nom.delete(0, "end")
        self._cargar_todo_supervisor()

    def _agregar_turno(self):
        try:
            asi.guardar_turno(self.t_nom.get(), self.t_ent.get(), self.t_sal.get(), self.t_com.get() or 60, self.t_dias.get() or "Lun,Mar,Mie,Jue,Vie,Sab")
        except Exception as ex:
            messagebox.showwarning("Turno", str(ex), parent=self)
            return
        self.t_nom.delete(0, "end")
        self._cargar_todo_supervisor()

    def _cargar_todo_supervisor(self):
        sucs = asi.listar_sucursales()
        nombres_suc = [s["nombre"] for s in sucs] or [""]
        self.e_suc.configure(values=nombres_suc)
        self.cfg_suc_pc.configure(values=nombres_suc)
        self.r_suc.configure(values=["Todas"] + [s["nombre"] for s in sucs])
        self.lbl_lista_suc.configure(
            text="\n".join(f"• {s['nombre']} ({s['tipo']})" for s in sucs) if sucs else "(Catálogo vacío: agrega tus sucursales arriba)"
        )

        turnos = asi.listar_turnos()
        self._mapa_turnos = {t["nombre"]: t["id"] for t in turnos}
        self.e_turno.configure(values=["Sin turno"] + [t["nombre"] for t in turnos])
        self.lbl_lista_turnos.configure(
            text="\n".join(f"• {t['nombre']}: {t['hora_entrada']}–{t['hora_salida']} ({t['minutos_comida']}m comida, {t['dias']})" for t in turnos) if turnos else "(Sin turnos configurados)"
        )

        emps = asi.listar_empleados()
        propia = str(asi.obtener_config().get("sucursal_pc") or "").strip()
        if propia:
            emps = sorted(emps, key=lambda e: (str(e.get("sucursal") or "").strip() != propia, not e.get("activo"), str(e.get("nombre") or "")))
        for item in self.tb_emp.get_children():
            self.tb_emp.delete(item)
        opts_emp = []
        for e in emps:
            est = "Activo" if e["activo"] else "Baja"
            self.tb_emp.insert("", "end", iid=e["numero_empleado"], values=(e["numero_empleado"], e["nombre"], e["curp"], e["puesto"], e["sucursal"], e["turno_nombre"], est))
            opts_emp.append(f"{e['numero_empleado']} - {e['nombre']}")
        self.inc_emp.configure(values=opts_emp or [""])
        self.alt_emp.configure(values=opts_emp or [""])
        self.r_emp.configure(values=["Todos"] + opts_emp)
        if opts_emp:
            if not self.inc_emp.get():
                self.inc_emp.set(opts_emp[0])
            if not self.alt_emp.get():
                self.alt_emp.set(opts_emp[0])

        acls = asi.listar_aclaraciones()
        for item in self.tb_acl.get_children():
            self.tb_acl.delete(item)
        for a in acls:
            self.tb_acl.insert("", "end", iid=str(a["id"]), values=(a["id"], a["fecha_afectada"], f"{a['numero_empleado']} - {a['nombre_empleado']}", a["mensaje"], a["estado"], a["respuesta"] or ""))

        cfg = asi.obtener_config()
        for ent, k in (
            (self.cfg_razon, "razon_social"), (self.cfg_rfc, "rfc"), (self.cfg_rp, "registro_patronal"),
            (self.cfg_gracia, "minutos_gracia"), (self.cfg_ret_m, "limite_retardo_mayor"),
            (self.cfg_falta, "falta_despues_de"), (self.cfg_jornada, "horas_jornada_ordinaria"),
            (self.cfg_min_ext, "minutos_min_extra"), (self.cfg_regla_ext, "regla_horas_extra"),
        ):
            ent.delete(0, "end")
            ent.insert(0, cfg.get(k, ""))
        self.cfg_suc_pc.set(cfg.get("sucursal_pc", ""))
        try:
            from logica import sincronizacion as sinc
            self.cfg_suc_clave.set(sinc.sucursal_clave() or "(sin elegir)")
        except Exception:
            pass
        self._aplicar_modo_empleados()
