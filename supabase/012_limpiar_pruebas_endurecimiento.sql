-- 012_limpiar_pruebas_endurecimiento
-- Borra solo los datos de prueba de v1.0.7. checadas y correcciones son de solo inserción,
-- así que se desactivan sus triggers de borrado únicamente durante esta limpieza.
alter table public.checadas disable trigger trg_checadas_no_delete;
delete from public.checadas
 where numero_empleado in ('C901', 'C902', 'L901')
    or dispositivo_id in ('f30fcba8-259a-4623-a1ff-d1e8be5a85fc', '9f886725-a01d-44b9-9013-22e4528b9a3e', '11111111-1111-1111-1111-111111111111');
alter table public.checadas enable trigger trg_checadas_no_delete;
delete from public.aclaraciones where numero_empleado in ('C901', 'C902', 'L901') or mensaje like 'PRUEBA%';
delete from public.dispositivos where dispositivo_id in ('f30fcba8-259a-4623-a1ff-d1e8be5a85fc', '9f886725-a01d-44b9-9013-22e4528b9a3e');
delete from public.empleados where numero_empleado in ('C901', 'C902', 'L901');
delete from public.turnos where nombre = 'PRUEBA Matutino';
