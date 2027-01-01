-- 017_limpiar_prueba_windows_v107
-- Datos de la prueba en Windows con carpeta temporal. Se desactivan los triggers
-- de borrado solo durante esta limpieza y se vuelven a activar.
alter table public.checadas disable trigger trg_checadas_no_delete;
delete from public.checadas where dispositivo_id = '3a661e1b-4baa-404b-a17e-4f11cdc4eafb' or numero_empleado = '901';
alter table public.checadas enable trigger trg_checadas_no_delete;
delete from public.dispositivos where dispositivo_id = '3a661e1b-4baa-404b-a17e-4f11cdc4eafb';
