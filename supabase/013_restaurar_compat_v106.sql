-- 013_restaurar_compat_v106
-- 010 y 011 se aplicaron solo para probar el endurecimiento.
-- v1.0.6 sigue instalada y usa: select=* en empleados, PATCH del PIN,
-- subida de correcciones e inserción directa en dispositivos.
-- Esta migración devuelve esos permisos. La lista de RRHH, recibido_en,
-- la respuesta de aclaraciones y las columnas de aprobación (009) se quedan.
-- Las funciones nuevas se conservan para que v1.0.7 pueda usarlas.
-- Para activar el endurecimiento cuando todas las tiendas tengan v1.0.7,
-- volver a aplicar 010_endurecer_tiendas_PENDIENTE.sql y luego
-- 011_corregir_rol_en_triggers.sql (011 corrige el rol dentro de los triggers).

grant select on public.empleados to anon;
grant update (pin_sal, pin_hash, pin_vueltas) on public.empleados to anon;
drop policy if exists empleados_pin_tienda on public.empleados;
create policy empleados_pin_tienda on public.empleados
    for update to anon
    using (true)
    with check (true);

grant insert (id, checada_id, numero_empleado, curp, fecha_afectada, tipo_incidencia, valor_ajustado,
              motivo, autorizado_por, fecha_hora, hash_anterior, hash_registro, dispositivo_id)
    on public.correcciones to anon;
grant select (id) on public.correcciones to anon;
drop policy if exists correcciones_insercion_tienda on public.correcciones;
create policy correcciones_insercion_tienda on public.correcciones
    for insert to anon with check (true);
drop policy if exists correcciones_conflicto_tienda on public.correcciones;
create policy correcciones_conflicto_tienda on public.correcciones
    for select to anon using (true);

grant insert on public.dispositivos to anon;
grant update on public.dispositivos to anon;
drop policy if exists dispositivos_alta_tienda on public.dispositivos;
create policy dispositivos_alta_tienda on public.dispositivos
    for insert to anon with check (true);
drop policy if exists dispositivos_ping_tienda on public.dispositivos;
create policy dispositivos_ping_tienda on public.dispositivos
    for update to anon using (true) with check (true);

alter table public.checadas disable trigger trg_checadas_dispositivo_aprobado;
