-- 014_limpiar_pruebas_compat
alter table public.checadas disable trigger trg_checadas_no_delete;
alter table public.correcciones disable trigger trg_correcciones_no_delete;
delete from public.checadas where numero_empleado in ('L906', 'L907')
   or dispositivo_id in ('b51bcae6-40f8-42f0-a614-e7ad4f2eec99', 'b7fddd21-c3a8-43c1-ba4d-5b0181d0880b');
delete from public.correcciones where numero_empleado in ('L906', 'L907');
alter table public.checadas enable trigger trg_checadas_no_delete;
alter table public.correcciones enable trigger trg_correcciones_no_delete;
delete from public.aclaraciones where numero_empleado in ('L906', 'L907');
delete from public.dispositivos where dispositivo_id in ('b51bcae6-40f8-42f0-a614-e7ad4f2eec99', 'b7fddd21-c3a8-43c1-ba4d-5b0181d0880b');
delete from public.empleados where numero_empleado in ('L906', 'L907');
