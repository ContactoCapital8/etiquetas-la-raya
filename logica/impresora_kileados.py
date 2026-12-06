import win32print
import win32ui
import win32con
import os 
import sys
import json
from io import BytesIO
from PIL import Image, ImageWin 

# --- LIBRERÍA DE CÓDIGOS QR ---
try:
    import qrcode
    QR_INSTALADO = True
except ImportError:
    QR_INSTALADO = False

def obtener_ruta_raiz():
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    else:
        return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def cargar_impresora_config():
    ruta_config = os.path.join(obtener_ruta_raiz(), "config.json")
    try:
        with open(ruta_config, "r") as f:
            config = json.load(f)
            return config.get("impresora_activa", "")
    except:
        return ""

def motor_de_impresion_kileados(codigo_a_imprimir, nombre_producto, cantidad, impresora_seleccionada=None):
    if not QR_INSTALADO:
        return False, "Falta el componente qrcode. Abre tu terminal e instala con:\npip install qrcode"

    try:
        if not impresora_seleccionada:
            impresora_seleccionada = cargar_impresora_config()
        
        nombre_impresora = impresora_seleccionada if impresora_seleccionada else win32print.GetDefaultPrinter()
        
        # --- 1. OBTENEMOS EL ANCHO DEL PAPEL PRIMERO ---
        hdc = win32ui.CreateDC()
        hdc.CreatePrinterDC(nombre_impresora)
        ancho_papel = hdc.GetDeviceCaps(8)
        
        # --- 2. GENERAMOS EL CÓDIGO QR ---
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=10,
            border=2, 
        )
        qr.add_data(codigo_a_imprimir)
        qr.make(fit=True)
        
        img_qr = qr.make_image(fill_color="black", back_color="white").convert("RGB")
        
        # --- 3. ESCALADO PERFECTO PARA TÉRMICA (AJUSTADO A 45% - 30% más pequeño) ---
        nuevo_tamaño = int(ancho_papel * 0.45) 
        
        # NEAREST mantiene los bordes del QR 100% afilados
        img_qr_red = img_qr.resize((nuevo_tamaño, nuevo_tamaño), Image.NEAREST)
        dib_qr = ImageWin.Dib(img_qr_red)

        # --- 4. CONEXIÓN E IMPRESIÓN ---
        hdc.StartDoc(f"Kil_{codigo_a_imprimir}")
        
        # Fuentes
        f_nom = win32ui.CreateFont({'name': 'Arial', 'height': 45, 'weight': 700})
        f_cod = win32ui.CreateFont({'name': 'Arial', 'height': 30, 'weight': 700})
        
        DT_CENTER = 1
        DT_SINGLELINE = 32
        DT_VCENTER = 4

        for i in range(cantidad):
            hdc.StartPage()
            
            # Dibujar Nombre
            hdc.SelectObject(f_nom)
            rect_nom = (0, 15, ancho_papel, 75)
            hdc.DrawText(str(nombre_producto)[:26], rect_nom, DT_CENTER | DT_SINGLELINE | DT_VCENTER)
            
            # Dibujar el QR (ahora es más pequeño, ajusté un poco la posición Y para balancearlo)
            x_pos = (ancho_papel - nuevo_tamaño) // 2
            y_pos = 95 
            dib_qr.draw(hdc.GetHandleOutput(), (x_pos, y_pos, x_pos + nuevo_tamaño, y_pos + nuevo_tamaño))
            
            # Dibujar el número en texto debajo del QR
            hdc.SelectObject(f_cod)
            # El texto sube automáticamente gracias a que "nuevo_tamaño" ahora es un valor menor
            rect_cod = (0, y_pos + nuevo_tamaño + 10, ancho_papel, y_pos + nuevo_tamaño + 50)
            hdc.DrawText(codigo_a_imprimir, rect_cod, DT_CENTER | DT_SINGLELINE | DT_VCENTER)
            
            hdc.EndPage()
            
        hdc.EndDoc()
        hdc.DeleteDC()
        
        return True, f"Se enviaron {cantidad} etiquetas QR a la impresora."
        
    except Exception as e: 
        return False, f"Error al imprimir QR:\n{str(e)}"