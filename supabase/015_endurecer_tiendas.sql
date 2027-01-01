-- 010_endurecer_tiendas (APLICAR SOLO CUANDO v1.0.7 ESTÉ INSTALADA EN LAS TIENDAS)
-- Rompe clientes v1.0.6: ellos leen empleados con select=* (incluye curp y PIN),
-- cambian el PIN con PATCH directo, suben correcciones y no solicitan aprobación.
-- Mientras tanto este archivo queda guardado sin aplicar.

-- ---------------------------------------------------------------------
-- 2. empleados: anon solo ve columnas no sensibles, nunca curp ni PIN.
-- ---------------------------------------------------------------------
revoke select on public.empleados from anon;
grant select (numero_empleado, nombre, puesto, sucursal_clave, turno_id, activo)
    on public.empleados to anon;

-- El cambio de PIN ya no se hace con UPDATE directo.
drop policy if exists empleados_pin_tienda on public.empleados;
revoke update (pin_sal, pin_hash, pin_vueltas) on public.empleados from anon;

-- PIN de los empleados activos de la sucursal, solo para un equipo aprobado.
create or replace function public.pines_sucursal(p_clave text, p_dispositivo uuid)
returns table (numero_empleado text, pin_sal text, pin_hash text, pin_vueltas integer)
language sql
stable
security definer
set search_path = ''
as $$
    select e.numero_empleado, e.pin_sal, e.pin_hash, e.pin_vueltas
    from public.empleados e
    where e.sucursal_clave = p_clave
      and e.activo
      and exists (
          select 1 from public.dispositivos d
          where d.dispositivo_id = p_dispositivo::text
            and d.aprobado
            and d.sucursal_clave = p_clave
      );
$$;
revoke all on function public.pines_sucursal(text, uuid) from public, authenticated;
grant execute on function public.pines_sucursal(text, uuid) to anon;

-- Cambio de PIN desde la tienda: solo el hash, solo empleados de la sucursal del equipo aprobado.
create or replace function public.cambiar_pin_tienda(
    p_dispositivo uuid,
    p_numero_empleado text,
    p_pin_sal text,
    p_pin_hash text,
    p_pin_vueltas integer
)
returns boolean
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_suc text;
    v_n integer;
begin
    select d.sucursal_clave into v_suc
    from public.dispositivos d
    where d.dispositivo_id = p_dispositivo::text and d.aprobado;
    if v_suc is null then
        raise exception 'Equipo no aprobado por RRHH.' using errcode = 'insufficient_privilege';
    end if;
    if p_pin_sal is null or p_pin_hash is null or length(p_pin_hash) < 32 or length(p_pin_sal) < 16 then
        raise exception 'Datos de PIN no válidos.';
    end if;
    update public.empleados e
       set pin_sal = p_pin_sal,
           pin_hash = p_pin_hash,
           pin_vueltas = coalesce(p_pin_vueltas, 200000)
     where e.numero_empleado = p_numero_empleado
       and e.sucursal_clave = v_suc;
    get diagnostics v_n = row_count;
    return v_n = 1;
end;
$$;
revoke all on function public.cambiar_pin_tienda(uuid, text, text, text, integer) from public, authenticated;
grant execute on function public.cambiar_pin_tienda(uuid, text, text, text, integer) to anon;

-- ---------------------------------------------------------------------
-- 3. correcciones: solo RRHH inserta; autorizado_por sale de auth.uid().
-- ---------------------------------------------------------------------
drop policy if exists correcciones_insercion_tienda on public.correcciones;
drop policy if exists correcciones_conflicto_tienda on public.correcciones;
revoke insert on public.correcciones from anon;
revoke select (id) on public.correcciones from anon;

grant insert (id, checada_id, numero_empleado, curp, fecha_afectada, tipo_incidencia, valor_ajustado,
              motivo, fecha_hora, hash_anterior, hash_registro, dispositivo_id)
    on public.correcciones to authenticated;
grant select on public.correcciones to authenticated;
drop policy if exists correcciones_insercion_rrhh on public.correcciones;
create policy correcciones_insercion_rrhh on public.correcciones
    for insert to authenticated
    with check ((select privado.es_rrhh()));

create or replace function privado.correccion_autorizado_por()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
    if current_user = 'authenticated' then
        select coalesce(u.email, (select auth.uid())::text) into new.autorizado_por
        from auth.users u where u.id = (select auth.uid());
        if new.autorizado_por is null then
            new.autorizado_por := (select auth.uid())::text;
        end if;
    end if;
    return new;
end;
$$;
revoke all on function privado.correccion_autorizado_por() from public, anon, authenticated;
drop trigger if exists trg_correcciones_autorizado on public.correcciones;
create trigger trg_correcciones_autorizado before insert on public.correcciones
    for each row execute function privado.correccion_autorizado_por();

-- ---------------------------------------------------------------------
-- 4. Equipos: solo un equipo aprobado puede insertar checadas.
--    Las solicitudes nuevas quedan pendientes (aprobado = false).
-- ---------------------------------------------------------------------
create or replace function privado.exigir_dispositivo_aprobado()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
    if current_user = 'anon' and not exists (
        select 1 from public.dispositivos d
        where d.dispositivo_id = new.dispositivo_id
          and d.aprobado
          and d.sucursal_clave = new.sucursal_clave
    ) then
        raise exception 'Este equipo no está aprobado por RRHH o no corresponde a la sucursal.'
            using errcode = 'insufficient_privilege';
    end if;
    return new;
end;
$$;
revoke all on function privado.exigir_dispositivo_aprobado() from public, anon, authenticated;
drop trigger if exists trg_checadas_dispositivo_aprobado on public.checadas;
create trigger trg_checadas_dispositivo_aprobado before insert on public.checadas
    for each row execute function privado.exigir_dispositivo_aprobado();

-- Solicitud de registro: el equipo se da de alta como pendiente sin poder leer la tabla.
create or replace function public.solicitar_registro_equipo(p_dispositivo uuid, p_clave text, p_nombre text default null)
returns text
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_aprobado boolean;
begin
    if p_clave !~ '^(T(0[1-9]|1[0-2])|B01)$' then
        raise exception 'Sucursal no válida.';
    end if;
    insert into public.dispositivos (dispositivo_id, sucursal_clave, nombre, visto_en)
    values (p_dispositivo::text, p_clave, left(p_nombre, 80), now())
    on conflict (dispositivo_id) do update
        set visto_en = now(),
            nombre = coalesce(public.dispositivos.nombre, excluded.nombre);
    select d.aprobado into v_aprobado from public.dispositivos d where d.dispositivo_id = p_dispositivo::text;
    return case when v_aprobado then 'aprobado' else 'pendiente' end;
end;
$$;
revoke all on function public.solicitar_registro_equipo(uuid, text, text) from public, authenticated;
grant execute on function public.solicitar_registro_equipo(uuid, text, text) to anon;

-- El ping directo de v1.0.6 deja de estar permitido para anon cuando se aplique esto;
-- v1.0.7 usa solicitar_registro_equipo.
drop policy if exists dispositivos_alta_tienda on public.dispositivos;
drop policy if exists dispositivos_ping_tienda on public.dispositivos;
revoke insert, update on public.dispositivos from anon;

-- Diferido: validar que checadas.numero_empleado exista en empleados solo cuando
-- la sucursal ya tiene empleados en la nube. Hoy los empleados viven en cada tienda
-- y la nube puede no tenerlos; se revisará cuando RRHH cargue a todos.

-- 013 había dejado desactivada la revisión de equipo aprobado.
alter table public.checadas enable trigger trg_checadas_dispositivo_aprobado;
