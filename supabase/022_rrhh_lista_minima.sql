-- =====================================================================
-- 022_rrhh_lista_minima  (BORRADOR — NO APLICAR SIN REVISIÓN)
--
-- La Raya · Asistencia · El programa de RRHH administra la lista mínima
-- de empleados y turnos que usan los checadores de las tiendas.
--
-- BORRADOR preparado por el bot de RRHH. Debe revisarlo el programador del
-- checador (Asistente de programación) antes de aplicarse en el proyecto
-- laraya-asistencia. No se ha aplicado en Supabase.
--
-- Condición de Aris: «lo de la nube solo es para tener "en vivo" las
-- asistencias». A la nube sube SOLO la lista mínima:
--   empleados: numero_empleado, nombre, sucursal_clave, turno_id, puesto,
--              activo, fecha_alta.
--   turnos:    nombre, hora_entrada, hora_salida, minutos_comida, dias, activo.
-- Nunca sube historial, CURP, RFC, NSS, domicilio, teléfono, sueldos ni
-- nada del expediente. No se crean tablas de historial en la nube.
-- La tolerancia de retardo se queda en RRHH: NO se agrega a turnos.
--
-- Qué NO cambia (checador v1.0.10):
--   * pines_todos, pines_sucursal, cambiar_pin_propio y
--     solicitar_registro_equipo conservan su firma, cuerpo y permisos.
--   * El insert de anon en checadas y sus triggers no se tocan.
--   * anon no recibe ningún permiso nuevo: no puede ejecutar las funciones
--     nuevas ni escribir en empleados o turnos.
--   * Las funciones nuevas nunca leen ni escriben PIN, hashes, huella ni CURP.
--   * Nunca se borra un empleado ni un turno: las bajas son activo = false.
-- =====================================================================

-- ---------------------------------------------------------------------
-- 1. Guardar un turno (alta o cambio).
--    p_id: id del turno en la nube si RRHH ya lo conoce; si es NULL se
--    busca por nombre (sin distinguir mayúsculas ni espacios de sobra).
--    Devuelve el id del turno en la nube, para que RRHH lo guarde.
-- ---------------------------------------------------------------------
create or replace function public.rrhh_guardar_turno(
    p_id bigint,
    p_nombre text,
    p_hora_entrada time,
    p_hora_salida time,
    p_minutos_comida integer,
    p_dias text,
    p_activo boolean
)
returns bigint
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_id bigint;
    v_nombre text := btrim(coalesce(p_nombre, ''));
begin
    -- Solo usuarios de RRHH con sesión iniciada.
    if (select auth.uid()) is null or not exists (
        select 1 from public.usuarios_rrhh u where u.user_id = (select auth.uid())
    ) then
        raise exception 'Solo un usuario de RRHH autorizado puede guardar turnos.'
            using errcode = 'insufficient_privilege';
    end if;

    if v_nombre = '' then
        raise exception 'El turno necesita nombre.';
    end if;
    if p_hora_entrada is null or p_hora_salida is null then
        raise exception 'El turno necesita hora de entrada y de salida.';
    end if;
    if p_minutos_comida is null or p_minutos_comida < 0 then
        raise exception 'Los minutos de comida no son válidos.';
    end if;
    if p_dias is null or btrim(p_dias) = '' then
        raise exception 'El turno necesita al menos un día de trabajo.';
    end if;
    if p_activo is null then
        raise exception 'Falta indicar si el turno está activo.';
    end if;

    if p_id is not null then
        select t.id into v_id from public.turnos t where t.id = p_id;
        if v_id is null then
            raise exception 'El turno % no existe en la nube.', p_id;
        end if;
    else
        select t.id into v_id
        from public.turnos t
        where lower(btrim(t.nombre)) = lower(v_nombre)
        order by t.id
        limit 1;
    end if;

    -- El nombre es único: no se permite repetirlo en otro turno.
    if exists (
        select 1 from public.turnos t
        where lower(btrim(t.nombre)) = lower(v_nombre)
          and (v_id is null or t.id <> v_id)
    ) then
        raise exception 'Ya existe otro turno con el nombre «%».', v_nombre;
    end if;

    if v_id is null then
        insert into public.turnos (nombre, hora_entrada, hora_salida, minutos_comida, dias, activo)
        values (v_nombre, p_hora_entrada, p_hora_salida, p_minutos_comida, btrim(p_dias), p_activo)
        returning id into v_id;
    else
        -- Idempotente: si ya está igual, no se escribe nada.
        update public.turnos t
           set nombre = v_nombre,
               hora_entrada = p_hora_entrada,
               hora_salida = p_hora_salida,
               minutos_comida = p_minutos_comida,
               dias = btrim(p_dias),
               activo = p_activo
         where t.id = v_id
           and (t.nombre, t.hora_entrada, t.hora_salida, t.minutos_comida, t.dias, t.activo)
               is distinct from
               (v_nombre, p_hora_entrada, p_hora_salida, p_minutos_comida, btrim(p_dias), p_activo);
    end if;
    return v_id;
end;
$$;
comment on function public.rrhh_guardar_turno(bigint, text, time, time, integer, text, boolean) is
    'RRHH guarda un turno (lista mínima). Nunca borra: la baja es activo = false. Solo usuarios_rrhh.';

-- ---------------------------------------------------------------------
-- 2. Guardar un empleado (alta o cambio) por numero_empleado.
--    Nunca toca PIN, hashes, huella ni CURP. Nunca borra.
--    p_fecha_alta NULL: en un alta usa la fecha de hoy; en un cambio
--    conserva la fecha que ya tenía.
--    Devuelve la lista mínima guardada (sin CURP ni PIN).
-- ---------------------------------------------------------------------
create or replace function public.rrhh_guardar_empleado(
    p_numero_empleado text,
    p_nombre text,
    p_sucursal_clave text,
    p_turno_id bigint,
    p_puesto text,
    p_activo boolean,
    p_fecha_alta date
)
returns table (
    numero_empleado text,
    nombre text,
    sucursal_clave text,
    turno_id bigint,
    puesto text,
    activo boolean,
    fecha_alta date
)
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_numero text := btrim(coalesce(p_numero_empleado, ''));
    v_nombre text := btrim(coalesce(p_nombre, ''));
    v_suc text := nullif(btrim(coalesce(p_sucursal_clave, '')), '');
    v_puesto text := btrim(coalesce(p_puesto, ''));
    v_existe boolean;
begin
    if (select auth.uid()) is null or not exists (
        select 1 from public.usuarios_rrhh u where u.user_id = (select auth.uid())
    ) then
        raise exception 'Solo un usuario de RRHH autorizado puede guardar empleados.'
            using errcode = 'insufficient_privilege';
    end if;

    if v_numero = '' then
        raise exception 'Falta el número de empleado.';
    end if;
    if v_nombre = '' then
        raise exception 'Falta el nombre del empleado.';
    end if;
    if p_activo is null then
        raise exception 'Falta indicar si el empleado está activo.';
    end if;
    if v_suc is not null and not exists (select 1 from public.sucursales s where s.clave = v_suc) then
        raise exception 'La sucursal % no existe en la nube.', v_suc;
    end if;
    if p_turno_id is not null and not exists (select 1 from public.turnos t where t.id = p_turno_id) then
        raise exception 'El turno % no existe en la nube.', p_turno_id;
    end if;

    select exists (select 1 from public.empleados e where e.numero_empleado = v_numero) into v_existe;

    if not v_existe then
        -- Alta: sin PIN. El PIN se asigna por el procedimiento del checador, no desde aquí.
        insert into public.empleados (numero_empleado, nombre, sucursal_clave, turno_id, puesto, activo, fecha_alta, fecha_baja)
        values (v_numero, v_nombre, v_suc, p_turno_id, v_puesto, p_activo,
                coalesce(p_fecha_alta, current_date),
                case when p_activo then null else current_date end);
    else
        -- Cambio: solo columnas de la lista mínima. Idempotente.
        update public.empleados e
           set nombre = v_nombre,
               sucursal_clave = v_suc,
               turno_id = p_turno_id,
               puesto = v_puesto,
               activo = p_activo,
               fecha_alta = coalesce(p_fecha_alta, e.fecha_alta),
               fecha_baja = case
                   when p_activo then null
                   when e.activo then current_date
                   else e.fecha_baja
               end,
               actualizado_en = now()
         where e.numero_empleado = v_numero
           and (e.nombre, e.sucursal_clave, e.turno_id, e.puesto, e.activo, e.fecha_alta)
               is distinct from
               (v_nombre, v_suc, p_turno_id, v_puesto, p_activo, coalesce(p_fecha_alta, e.fecha_alta));
    end if;

    return query
        select e.numero_empleado, e.nombre, e.sucursal_clave, e.turno_id, e.puesto, e.activo, e.fecha_alta
        from public.empleados e
        where e.numero_empleado = v_numero;
end;
$$;
comment on function public.rrhh_guardar_empleado(text, text, text, bigint, text, boolean, date) is
    'RRHH guarda la lista mínima de un empleado por numero_empleado. Nunca toca PIN ni CURP; nunca borra (baja = activo false). Solo usuarios_rrhh.';

-- ---------------------------------------------------------------------
-- 3. Leer la lista mínima actual (para «Comparar con la nube»).
--    authenticated ya puede leer empleados, pero esa tabla incluye CURP y
--    el hash del PIN. Estas funciones devuelven SOLO la lista mínima.
-- ---------------------------------------------------------------------
create or replace function public.rrhh_leer_empleados()
returns table (
    numero_empleado text,
    nombre text,
    sucursal_clave text,
    turno_id bigint,
    puesto text,
    activo boolean,
    fecha_alta date
)
language plpgsql
stable
security definer
set search_path = ''
as $$
begin
    if (select auth.uid()) is null or not exists (
        select 1 from public.usuarios_rrhh u where u.user_id = (select auth.uid())
    ) then
        raise exception 'Solo un usuario de RRHH autorizado puede leer la lista de empleados.'
            using errcode = 'insufficient_privilege';
    end if;
    return query
        select e.numero_empleado, e.nombre, e.sucursal_clave, e.turno_id, e.puesto, e.activo, e.fecha_alta
        from public.empleados e
        order by e.numero_empleado;
end;
$$;
comment on function public.rrhh_leer_empleados() is
    'Lista mínima de empleados para RRHH, sin CURP ni PIN. Solo usuarios_rrhh.';

create or replace function public.rrhh_leer_turnos()
returns table (
    id bigint,
    nombre text,
    hora_entrada time,
    hora_salida time,
    minutos_comida integer,
    dias text,
    activo boolean
)
language plpgsql
stable
security definer
set search_path = ''
as $$
begin
    if (select auth.uid()) is null or not exists (
        select 1 from public.usuarios_rrhh u where u.user_id = (select auth.uid())
    ) then
        raise exception 'Solo un usuario de RRHH autorizado puede leer los turnos.'
            using errcode = 'insufficient_privilege';
    end if;
    return query
        select t.id, t.nombre, t.hora_entrada, t.hora_salida, t.minutos_comida, t.dias, t.activo
        from public.turnos t
        order by t.id;
end;
$$;
comment on function public.rrhh_leer_turnos() is
    'Turnos de la nube para RRHH. Solo usuarios_rrhh.';

-- ---------------------------------------------------------------------
-- 4. Permisos: nadie por defecto, nada para anon, solo authenticated.
--    Dentro de cada función se exige además estar en usuarios_rrhh.
-- ---------------------------------------------------------------------
revoke all on function public.rrhh_guardar_turno(bigint, text, time, time, integer, text, boolean) from public, anon;
revoke all on function public.rrhh_guardar_empleado(text, text, text, bigint, text, boolean, date) from public, anon;
revoke all on function public.rrhh_leer_empleados() from public, anon;
revoke all on function public.rrhh_leer_turnos() from public, anon;

grant execute on function public.rrhh_guardar_turno(bigint, text, time, time, integer, text, boolean) to authenticated;
grant execute on function public.rrhh_guardar_empleado(text, text, text, bigint, text, boolean, date) to authenticated;
grant execute on function public.rrhh_leer_empleados() to authenticated;
grant execute on function public.rrhh_leer_turnos() to authenticated;

-- Aviso para PostgREST: recargar el esquema de funciones.
notify pgrst, 'reload schema';
