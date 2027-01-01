-- 004_pin_desde_tienda
-- Los equipos de tienda (llave publicable = anon) pueden cambiar SOLO el hash del PIN
-- de un empleado. No pueden cambiar nombre, puesto, sucursal, estado, etc.
-- La función es SECURITY DEFINER porque RLS no permite limitar columnas; por eso
-- vive en un esquema no expuesto (privado) y solo actualiza esas tres columnas.

create schema if not exists privado;
revoke all on schema privado from public;
grant usage on schema privado to anon;

create or replace function privado.proteger_pin_empleado()
returns trigger
language plpgsql
security invoker
set search_path = ''
as $$
begin
    -- Si quien actualiza es un equipo de tienda, solo pueden cambiar las columnas del PIN.
    if current_user = 'anon' then
        if new.id is distinct from old.id
           or new.numero_empleado is distinct from old.numero_empleado
           or new.curp is distinct from old.curp
           or new.nombre is distinct from old.nombre
           or new.puesto is distinct from old.puesto
           or new.sucursal_clave is distinct from old.sucursal_clave
           or new.turno_id is distinct from old.turno_id
           or new.activo is distinct from old.activo
           or new.fecha_alta is distinct from old.fecha_alta
           or new.fecha_baja is distinct from old.fecha_baja then
            raise exception 'Los equipos de tienda solo pueden cambiar el PIN.'
                using errcode = 'insufficient_privilege';
        end if;
    end if;
    new.actualizado_en := now();
    return new;
end;
$$;
revoke all on function privado.proteger_pin_empleado() from public, anon, authenticated;

drop trigger if exists trg_empleados_proteger_pin on public.empleados;
create trigger trg_empleados_proteger_pin
    before update on public.empleados
    for each row execute function privado.proteger_pin_empleado();

-- Permiso de UPDATE solo en las columnas del PIN.
grant update (pin_sal, pin_hash, pin_vueltas) on public.empleados to anon;

create policy empleados_pin_tienda on public.empleados
    for update to anon
    using (true)
    with check (true);
