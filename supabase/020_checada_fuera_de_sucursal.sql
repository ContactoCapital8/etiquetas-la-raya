-- 020_checada_fuera_de_sucursal
-- Un equipo aprobado puede bajar los PIN (solo el hash) de todos los empleados activos,
-- para que alguien pueda checar en cualquier tienda.
-- sucursal_clave sigue siendo la tienda donde se checó.
-- sucursal_empleado: sucursal del empleado al momento de la checada, puesta por el servidor.
-- fuera_de_sucursal: true si checó en una tienda distinta a la suya. Lo calcula el servidor.

create or replace function public.pines_todos(p_dispositivo uuid)
returns table (
    numero_empleado text,
    nombre text,
    puesto text,
    sucursal_clave text,
    turno_id bigint,
    activo boolean,
    pin_sal text,
    pin_hash text,
    pin_vueltas integer
)
language sql
stable
security definer
set search_path = ''
as $$
    select e.numero_empleado, e.nombre, e.puesto, e.sucursal_clave, e.turno_id, e.activo,
           e.pin_sal, e.pin_hash, e.pin_vueltas
    from public.empleados e
    where e.activo
      and exists (
          select 1 from public.dispositivos d
          where d.dispositivo_id = p_dispositivo::text
            and d.aprobado
      );
$$;
revoke all on function public.pines_todos(uuid) from public, authenticated;
grant execute on function public.pines_todos(uuid) to anon;

alter table public.checadas add column if not exists sucursal_empleado text;
alter table public.checadas add column if not exists fuera_de_sucursal boolean not null default false;

comment on column public.checadas.sucursal_clave is 'Tienda donde se hizo la checada.';
comment on column public.checadas.sucursal_empleado is 'Sucursal del empleado al momento de la checada. La pone el servidor.';
comment on column public.checadas.fuera_de_sucursal is 'true si la checada fue en una tienda distinta a la sucursal del empleado. Lo calcula el servidor.';

create or replace function privado.marcar_sucursal_empleado()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_suc text;
begin
    select e.sucursal_clave into v_suc
    from public.empleados e
    where e.numero_empleado = new.numero_empleado;
    new.sucursal_empleado := v_suc;
    new.fuera_de_sucursal := v_suc is not null and v_suc is distinct from new.sucursal_clave;
    return new;
end;
$$;
revoke all on function privado.marcar_sucursal_empleado() from public, anon, authenticated;
drop trigger if exists trg_checadas_sucursal_empleado on public.checadas;
create trigger trg_checadas_sucursal_empleado
before insert on public.checadas
for each row execute function privado.marcar_sucursal_empleado();
