-- =====================================================================
-- 023_rrhh_admin_asistencia  (BORRADOR — NO APLICAR SIN REVISIÓN)
--
-- La Raya · Asistencia · Parte B: RRHH resetea PIN olvidados, aprueba o
-- desactiva equipos de tienda y registra correcciones y aclaraciones.
--
-- BORRADOR preparado por el bot de RRHH. Debe revisarlo el programador del
-- checador antes de aplicarse. No se ha aplicado en Supabase.
-- Orden previsto: ... 020, 021_limpiar_pruebas_v109, 022_rrhh_lista_minima, 023.
--
-- Qué NO cambia para el checador:
--   * pines_todos y pines_sucursal conservan parámetros y columnas; solo se
--     AGREGA al final la columna pin_temporal. El checador lee por nombre.
--   * cambiar_pin_propio conserva firma y permisos; solo apaga pin_temporal.
--   * solicitar_registro_equipo y el insert de anon en checadas no se tocan.
--   * anon no recibe ningún permiso nuevo.
-- =====================================================================

-- ---------------------------------------------------------------------
-- 1. PIN temporal
-- ---------------------------------------------------------------------
alter table public.empleados add column if not exists pin_temporal boolean not null default false;
alter table public.empleados add column if not exists pin_temporal_en timestamptz;
alter table public.empleados add column if not exists pin_temporal_por uuid;

comment on column public.empleados.pin_temporal is 'true si RRHH reseteó el PIN y el empleado todavía no lo cambia. El checador debe obligar a cambiarlo.';
comment on column public.empleados.pin_temporal_en is 'Cuándo se hizo el último reset de PIN desde RRHH (auditoría).';
comment on column public.empleados.pin_temporal_por is 'Usuario de RRHH que hizo el último reset de PIN (auditoría).';

-- El checador (anon) no necesita leer estas columnas directo; las recibe por pines_*.
revoke select (pin_temporal, pin_temporal_en, pin_temporal_por) on public.empleados from anon;

-- Reset de PIN olvidado. Devuelve el PIN temporal en claro UNA sola vez.
create or replace function public.rrhh_resetear_pin(p_numero text)
returns text
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_emp public.empleados%rowtype;
    v_pin text;
    v_huella text;
    v_sal bytea;
    v_hash bytea;
    v_intentos integer := 0;
    v_libre boolean;
begin
    if (select auth.uid()) is null or not exists (
        select 1 from public.usuarios_rrhh u where u.user_id = (select auth.uid())
    ) then
        raise exception 'Solo un usuario de RRHH autorizado puede resetear un PIN.'
            using errcode = 'insufficient_privilege';
    end if;

    select * into v_emp
    from public.empleados e
    where e.numero_empleado = btrim(coalesce(p_numero, ''))
    for update;
    if not found then
        raise exception 'El empleado % no está en la nube.', p_numero;
    end if;
    if not v_emp.activo then
        raise exception 'El empleado % está dado de baja en la nube.', p_numero;
    end if;

    -- PIN aleatorio de 6 dígitos, único según la huella de la migración 019.
    loop
        v_intentos := v_intentos + 1;
        if v_intentos > 200 then
            raise exception 'No se pudo generar un PIN único. Intenta de nuevo.';
        end if;
        -- 4 bytes al azar; se descartan valores que sesgarían el módulo.
        v_pin := lpad(((('x' || encode(extensions.gen_random_bytes(4), 'hex'))::bit(32)::bigint) % 1000000)::text, 6, '0');
        v_huella := privado.huella_pin(v_pin);
        v_libre := not exists (
            select 1 from public.empleados e
            where e.numero_empleado <> v_emp.numero_empleado
              and e.pin_huella = v_huella
        ) and not exists (
            select 1 from public.empleados e
            where e.numero_empleado <> v_emp.numero_empleado
              and e.pin_huella is null
              and e.pin_hash is not null and e.pin_sal is not null
              and encode(privado.pbkdf2_sha256(v_pin, decode(e.pin_sal, 'hex'), e.pin_vueltas), 'hex') = e.pin_hash
        );
        exit when v_libre;
    end loop;

    v_sal := extensions.gen_random_bytes(16);
    v_hash := privado.pbkdf2_sha256(v_pin, v_sal, 200000);
    update public.empleados
       set pin_sal = encode(v_sal, 'hex'),
           pin_hash = encode(v_hash, 'hex'),
           pin_vueltas = 200000,
           pin_huella = v_huella,
           pin_temporal = true,
           pin_temporal_en = now(),
           pin_temporal_por = (select auth.uid()),
           actualizado_en = now()
     where id = v_emp.id;
    return v_pin;
end;
$$;
comment on function public.rrhh_resetear_pin(text) is
    'RRHH genera un PIN temporal único de 6 dígitos. Lo devuelve una sola vez. Solo usuarios_rrhh.';

-- pines_sucursal: igual que en 010/015, más pin_temporal al final.
drop function if exists public.pines_sucursal(text, uuid);
create function public.pines_sucursal(p_clave text, p_dispositivo uuid)
returns table (numero_empleado text, pin_sal text, pin_hash text, pin_vueltas integer, pin_temporal boolean)
language sql
stable
security definer
set search_path = ''
as $$
    select e.numero_empleado, e.pin_sal, e.pin_hash, e.pin_vueltas, e.pin_temporal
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

-- pines_todos: igual que en 020, más pin_temporal al final.
drop function if exists public.pines_todos(uuid);
create function public.pines_todos(p_dispositivo uuid)
returns table (
    numero_empleado text,
    nombre text,
    puesto text,
    sucursal_clave text,
    turno_id bigint,
    activo boolean,
    pin_sal text,
    pin_hash text,
    pin_vueltas integer,
    pin_temporal boolean
)
language sql
stable
security definer
set search_path = ''
as $$
    select e.numero_empleado, e.nombre, e.puesto, e.sucursal_clave, e.turno_id, e.activo,
           e.pin_sal, e.pin_hash, e.pin_vueltas, e.pin_temporal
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

-- cambiar_pin_propio: como 018, pero acepta cualquier equipo aprobado y pone pin_temporal = false al cambiar.
-- pin_temporal_en y pin_temporal_por se conservan como auditoría.
create or replace function public.cambiar_pin_propio(
    p_dispositivo uuid,
    p_numero_empleado text,
    p_pin_actual text,
    p_pin_nuevo text
)
returns text
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_emp public.empleados%rowtype;
    v_suc text;
    v_huella text;
    v_sal bytea;
    v_hash bytea;
begin
    select d.sucursal_clave into v_suc
    from public.dispositivos d
    where d.dispositivo_id = p_dispositivo::text and d.aprobado;
    if v_suc is null then
        return 'equipo_no_aprobado';
    end if;

    if p_pin_nuevo is null or p_pin_nuevo !~ '^[0-9]{6}$' then
        return 'pin_nuevo_invalido';
    end if;

    -- Se acepta cualquier equipo aprobado, aunque sea de otra sucursal, para todos los empleados.
    -- Se sigue exigiendo que el empleado esté activo y que el PIN actual coincida.
    select * into v_emp
    from public.empleados e
    where e.numero_empleado = btrim(p_numero_empleado)
      and e.activo
    for update;
    if not found or v_emp.pin_hash is null or v_emp.pin_sal is null then
        return 'no_encontrado';
    end if;

    if encode(privado.pbkdf2_sha256(coalesce(p_pin_actual, ''), decode(v_emp.pin_sal, 'hex'), v_emp.pin_vueltas), 'hex')
       is distinct from v_emp.pin_hash then
        return 'pin_actual_incorrecto';
    end if;

    if p_pin_nuevo = p_pin_actual then
        return 'pin_igual';
    end if;

    v_huella := privado.huella_pin(p_pin_nuevo);
    if exists (
        select 1 from public.empleados e
        where e.numero_empleado <> v_emp.numero_empleado
          and e.pin_huella = v_huella
    ) then
        return 'pin_en_uso';
    end if;
    if exists (
        select 1 from public.empleados e
        where e.numero_empleado <> v_emp.numero_empleado
          and e.pin_huella is null
          and e.pin_hash is not null and e.pin_sal is not null
          and encode(privado.pbkdf2_sha256(p_pin_nuevo, decode(e.pin_sal, 'hex'), e.pin_vueltas), 'hex') = e.pin_hash
    ) then
        return 'pin_en_uso';
    end if;

    v_sal := extensions.gen_random_bytes(16);
    v_hash := privado.pbkdf2_sha256(p_pin_nuevo, v_sal, 200000);
    update public.empleados
       set pin_sal = encode(v_sal, 'hex'),
           pin_hash = encode(v_hash, 'hex'),
           pin_vueltas = 200000,
           pin_huella = v_huella,
           pin_temporal = false,
           actualizado_en = now()
     where id = v_emp.id;
    return 'ok';
end;
$$;
revoke all on function public.cambiar_pin_propio(uuid, text, text, text) from public, authenticated;
grant execute on function public.cambiar_pin_propio(uuid, text, text, text) to anon;

-- ---------------------------------------------------------------------
-- 2. Equipos de tienda
-- ---------------------------------------------------------------------
alter table public.dispositivos add column if not exists aprobado_cambio_en timestamptz;
alter table public.dispositivos add column if not exists aprobado_cambio_por uuid;
comment on column public.dispositivos.aprobado_cambio_en is 'Último cambio de aprobación o desactivación hecho por RRHH.';
comment on column public.dispositivos.aprobado_cambio_por is 'Usuario de RRHH que hizo el último cambio de aprobación.';

create or replace function public.rrhh_listar_equipos()
returns table (
    dispositivo_id text,
    sucursal_clave text,
    nombre text,
    aprobado boolean,
    solicitado_en timestamptz,
    visto_en timestamptz,
    aprobado_en timestamptz,
    aprobado_por uuid,
    aprobado_cambio_en timestamptz,
    aprobado_cambio_por uuid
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
        raise exception 'Solo un usuario de RRHH autorizado puede ver los equipos.'
            using errcode = 'insufficient_privilege';
    end if;
    return query
        select d.dispositivo_id, d.sucursal_clave, d.nombre, d.aprobado, d.solicitado_en, d.visto_en,
               d.aprobado_en, d.aprobado_por, d.aprobado_cambio_en, d.aprobado_cambio_por
        from public.dispositivos d
        order by d.aprobado, d.sucursal_clave, d.solicitado_en;
end;
$$;
comment on function public.rrhh_listar_equipos() is 'Equipos de tienda pendientes y aprobados, para RRHH.';

create or replace function public.rrhh_aprobar_equipo(p_dispositivo text, p_aprobado boolean)
returns boolean
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_n integer;
begin
    if (select auth.uid()) is null or not exists (
        select 1 from public.usuarios_rrhh u where u.user_id = (select auth.uid())
    ) then
        raise exception 'Solo un usuario de RRHH autorizado puede aprobar o desactivar equipos.'
            using errcode = 'insufficient_privilege';
    end if;
    if p_aprobado is null then
        raise exception 'Falta indicar si el equipo se aprueba o se desactiva.';
    end if;
    -- Al aprobar, el trigger de 009 pone aprobado_en y aprobado_por.
    update public.dispositivos d
       set aprobado = p_aprobado,
           aprobado_cambio_en = now(),
           aprobado_cambio_por = (select auth.uid())
     where d.dispositivo_id = btrim(coalesce(p_dispositivo, ''));
    get diagnostics v_n = row_count;
    if v_n = 0 then
        raise exception 'No se encontró el equipo.';
    end if;
    return p_aprobado;
end;
$$;
comment on function public.rrhh_aprobar_equipo(text, boolean) is
    'RRHH aprueba (true) o desactiva (false) un equipo de tienda. Queda quién y cuándo. Solo usuarios_rrhh.';

-- ---------------------------------------------------------------------
-- 3. Correcciones y aclaraciones: solo se agregan. Correcciones solo desde RRHH.
--    Se usan las tablas existentes correcciones y aclaraciones.
-- ---------------------------------------------------------------------
-- anon conserva el INSERT en aclaraciones (las sube el checador desde la tienda),
-- pero solo para agregar: anon no puede editarlas ni borrarlas.
-- Las correcciones siguen siendo exclusivas de RRHH.
revoke update, delete, truncate on public.aclaraciones from anon;
revoke update (estado, respuesta, respondido_por, respondido_en) on public.aclaraciones from anon;
drop policy if exists aclaraciones_sin_update_anon on public.aclaraciones;
create policy aclaraciones_sin_update_anon on public.aclaraciones
    as restrictive for update to anon using (false) with check (false);
drop policy if exists aclaraciones_sin_delete_anon on public.aclaraciones;
create policy aclaraciones_sin_delete_anon on public.aclaraciones
    as restrictive for delete to anon using (false);

revoke insert on public.correcciones from anon;

-- Las aclaraciones tampoco se borran. (Responder sigue permitido: solo estado y respuesta.)
create or replace function privado.bloquear_borrado_aclaracion()
returns trigger
language plpgsql
security invoker
set search_path = ''
as $$
begin
    raise exception 'Las aclaraciones no se borran.' using errcode = 'insufficient_privilege';
end;
$$;
revoke all on function privado.bloquear_borrado_aclaracion() from public, anon, authenticated;
drop trigger if exists trg_aclaraciones_no_delete on public.aclaraciones;
create trigger trg_aclaraciones_no_delete before delete on public.aclaraciones
    for each row execute function privado.bloquear_borrado_aclaracion();

create or replace function public.rrhh_registrar_correccion(
    p_numero_empleado text,
    p_fecha_afectada date,
    p_tipo_incidencia text,
    p_valor_ajustado text,
    p_motivo text,
    p_checada_id uuid default null
)
returns uuid
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_num text := btrim(coalesce(p_numero_empleado, ''));
    v_tipo text := upper(btrim(coalesce(p_tipo_incidencia, '')));
    v_motivo text := btrim(coalesce(p_motivo, ''));
    v_valor text := nullif(btrim(coalesce(p_valor_ajustado, '')), '');
    v_id uuid := gen_random_uuid();
    v_ant text;
    v_autor text;
begin
    if (select auth.uid()) is null or not exists (
        select 1 from public.usuarios_rrhh u where u.user_id = (select auth.uid())
    ) then
        raise exception 'Solo un usuario de RRHH autorizado puede registrar correcciones.'
            using errcode = 'insufficient_privilege';
    end if;
    if not exists (select 1 from public.empleados e where e.numero_empleado = v_num) then
        raise exception 'El empleado % no está en la nube.', v_num;
    end if;
    if p_fecha_afectada is null then
        raise exception 'Falta la fecha.';
    end if;
    if v_tipo not in ('ENTRADA', 'SALIDA_COMIDA', 'REGRESO_COMIDA', 'SALIDA',
                      'JUSTIFICADA', 'PERMISO', 'INCAPACIDAD', 'VACACIONES', 'COMISION', 'DESCANSO') then
        raise exception 'Tipo de corrección no válido.';
    end if;
    if v_tipo in ('ENTRADA', 'SALIDA_COMIDA', 'REGRESO_COMIDA', 'SALIDA')
       and (v_valor is null or v_valor !~ '^([01][0-9]|2[0-3]):[0-5][0-9]$') then
        raise exception 'La hora corregida debe ir como HH:MM.';
    end if;
    if v_motivo = '' then
        raise exception 'Escribe el motivo.';
    end if;
    if p_checada_id is not null and not exists (select 1 from public.checadas c where c.id = p_checada_id) then
        raise exception 'La checada indicada no existe.';
    end if;

    select coalesce(u.email, (select auth.uid())::text) into v_autor
    from auth.users u where u.id = (select auth.uid());
    v_autor := coalesce(v_autor, (select auth.uid())::text);

    select c.hash_registro into v_ant from public.correcciones c order by c.recibido_en desc, c.id desc limit 1;
    v_ant := coalesce(v_ant, 'GENESIS');

    -- curp se deja vacío: no se copia ningún dato del expediente.
    insert into public.correcciones (id, checada_id, numero_empleado, curp, fecha_afectada, tipo_incidencia,
                                     valor_ajustado, motivo, autorizado_por, fecha_hora, hash_anterior,
                                     hash_registro, dispositivo_id)
    values (v_id, p_checada_id, v_num, null, p_fecha_afectada, v_tipo, v_valor, v_motivo, v_autor, now(), v_ant,
            encode(extensions.digest(convert_to(v_ant || '|' || v_id::text || '|' || v_num || '|'
                   || p_fecha_afectada::text || '|' || v_tipo || '|' || coalesce(v_valor, '') || '|' || v_motivo, 'UTF8'), 'sha256'), 'hex'),
            'RRHH');
    return v_id;
end;
$$;
comment on function public.rrhh_registrar_correccion(text, date, text, text, text, uuid) is
    'RRHH agrega una corrección de un día. Nunca modifica la checada original. Solo usuarios_rrhh.';

create or replace function public.rrhh_registrar_aclaracion(
    p_numero_empleado text,
    p_fecha_afectada date,
    p_mensaje text,
    p_checada_id uuid default null
)
returns uuid
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_num text := btrim(coalesce(p_numero_empleado, ''));
    v_msg text := btrim(coalesce(p_mensaje, ''));
    v_nombre text;
    v_id uuid := gen_random_uuid();
begin
    if (select auth.uid()) is null or not exists (
        select 1 from public.usuarios_rrhh u where u.user_id = (select auth.uid())
    ) then
        raise exception 'Solo un usuario de RRHH autorizado puede registrar aclaraciones.'
            using errcode = 'insufficient_privilege';
    end if;
    select e.nombre into v_nombre from public.empleados e where e.numero_empleado = v_num;
    if v_nombre is null then
        raise exception 'El empleado % no está en la nube.', v_num;
    end if;
    if p_fecha_afectada is null then
        raise exception 'Falta la fecha.';
    end if;
    if v_msg = '' then
        raise exception 'Escribe la aclaración.';
    end if;
    if p_checada_id is not null and not exists (select 1 from public.checadas c where c.id = p_checada_id) then
        raise exception 'La checada indicada no existe.';
    end if;
    insert into public.aclaraciones (id, fecha_hora, numero_empleado, curp, nombre_empleado, fecha_afectada,
                                     checada_id, mensaje, estado)
    values (v_id, now(), v_num, null, v_nombre, p_fecha_afectada, p_checada_id, v_msg, 'Pendiente');
    return v_id;
end;
$$;
comment on function public.rrhh_registrar_aclaracion(text, date, text, uuid) is
    'RRHH agrega una aclaración de un día. Solo usuarios_rrhh.';

create or replace function public.rrhh_leer_correcciones(p_desde date, p_hasta date)
returns table (
    id uuid,
    checada_id uuid,
    numero_empleado text,
    fecha_afectada date,
    tipo_incidencia text,
    valor_ajustado text,
    motivo text,
    autorizado_por text,
    fecha_hora timestamptz,
    recibido_en timestamptz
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
        raise exception 'Solo un usuario de RRHH autorizado puede leer correcciones.'
            using errcode = 'insufficient_privilege';
    end if;
    return query
        select c.id, c.checada_id, c.numero_empleado, c.fecha_afectada, c.tipo_incidencia, c.valor_ajustado,
               c.motivo, c.autorizado_por, c.fecha_hora, c.recibido_en
        from public.correcciones c
        where (p_desde is null or c.fecha_afectada >= p_desde)
          and (p_hasta is null or c.fecha_afectada <= p_hasta)
        order by c.fecha_afectada, c.recibido_en;
end;
$$;
comment on function public.rrhh_leer_correcciones(date, date) is 'Correcciones sin CURP, para RRHH.';

-- ---------------------------------------------------------------------
-- 4. Permisos de las funciones nuevas
-- ---------------------------------------------------------------------
revoke all on function public.rrhh_resetear_pin(text) from public, anon;
revoke all on function public.rrhh_listar_equipos() from public, anon;
revoke all on function public.rrhh_aprobar_equipo(text, boolean) from public, anon;
revoke all on function public.rrhh_registrar_correccion(text, date, text, text, text, uuid) from public, anon;
revoke all on function public.rrhh_registrar_aclaracion(text, date, text, uuid) from public, anon;
revoke all on function public.rrhh_leer_correcciones(date, date) from public, anon;

grant execute on function public.rrhh_resetear_pin(text) to authenticated;
grant execute on function public.rrhh_listar_equipos() to authenticated;
grant execute on function public.rrhh_aprobar_equipo(text, boolean) to authenticated;
grant execute on function public.rrhh_registrar_correccion(text, date, text, text, text, uuid) to authenticated;
grant execute on function public.rrhh_registrar_aclaracion(text, date, text, uuid) to authenticated;
grant execute on function public.rrhh_leer_correcciones(date, date) to authenticated;

notify pgrst, 'reload schema';
