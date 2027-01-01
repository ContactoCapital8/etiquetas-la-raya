-- 009_rrhh_allowlist (compatible con clientes v1.0.6)
-- Lista de usuarios de RRHH. Solo ellos pueden leer los datos del panel.
-- No cambia nada de lo que usan los equipos de tienda (rol anon).

create schema if not exists privado;
revoke all on schema privado from public;
grant usage on schema privado to anon, authenticated;

create table if not exists public.usuarios_rrhh (
    user_id    uuid primary key references auth.users (id) on delete cascade,
    correo     text,
    creado_en  timestamptz not null default now()
);
comment on table public.usuarios_rrhh is 'Usuarios de Supabase Auth autorizados como RRHH.';
alter table public.usuarios_rrhh enable row level security;
revoke all on public.usuarios_rrhh from anon, authenticated, public;
grant select on public.usuarios_rrhh to authenticated;
create policy usuarios_rrhh_verse on public.usuarios_rrhh
    for select to authenticated using (user_id = (select auth.uid()));

insert into public.usuarios_rrhh (user_id, correo)
select id, email from auth.users where email = 'contacto.capital8@gmail.com'
on conflict (user_id) do nothing;

-- Función de apoyo: ¿el usuario con sesión es de RRHH?
create or replace function privado.es_rrhh()
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
    select exists (select 1 from public.usuarios_rrhh u where u.user_id = (select auth.uid()));
$$;
revoke all on function privado.es_rrhh() from public, anon;
grant execute on function privado.es_rrhh() to authenticated;

-- Lecturas del panel: solo RRHH.
alter policy sucursales_lectura_rrhh   on public.sucursales   using ((select privado.es_rrhh()));
alter policy turnos_lectura_rrhh       on public.turnos       using ((select privado.es_rrhh()));
alter policy empleados_lectura_rrhh    on public.empleados    using ((select privado.es_rrhh()));
alter policy checadas_lectura_rrhh     on public.checadas     using ((select privado.es_rrhh()));
alter policy correcciones_lectura_rrhh on public.correcciones using ((select privado.es_rrhh()));
alter policy aclaraciones_lectura_rrhh on public.aclaraciones using ((select privado.es_rrhh()));
alter policy dispositivos_lectura_rrhh on public.dispositivos using ((select privado.es_rrhh()));

-- 6. RRHH puede responder aclaraciones: solo estado, respuesta, respondido_por y respondido_en.
grant update (estado, respuesta, respondido_por, respondido_en) on public.aclaraciones to authenticated;
create policy aclaraciones_respuesta_rrhh on public.aclaraciones
    for update to authenticated
    using ((select privado.es_rrhh()))
    with check ((select privado.es_rrhh()));

-- 5. recibido_en lo pone siempre el servidor.
create or replace function privado.fijar_recibido_en()
returns trigger
language plpgsql
security invoker
set search_path = ''
as $$
begin
    new.recibido_en := now();
    return new;
end;
$$;
revoke all on function privado.fijar_recibido_en() from public, anon, authenticated;

drop trigger if exists trg_checadas_recibido_en on public.checadas;
create trigger trg_checadas_recibido_en before insert on public.checadas
    for each row execute function privado.fijar_recibido_en();
drop trigger if exists trg_correcciones_recibido_en on public.correcciones;
create trigger trg_correcciones_recibido_en before insert on public.correcciones
    for each row execute function privado.fijar_recibido_en();
drop trigger if exists trg_aclaraciones_recibido_en on public.aclaraciones;
create trigger trg_aclaraciones_recibido_en before insert on public.aclaraciones
    for each row execute function privado.fijar_recibido_en();

-- anon ya no puede escribir recibido_en (los clientes no lo envían; usan el valor por defecto).
revoke insert on public.checadas, public.correcciones, public.aclaraciones from anon;
grant insert (id, dispositivo_id, numero_empleado, curp, nombre_empleado, sucursal_clave, fecha_hora, fecha, hora,
              tipo, metodo, es_alternativo, motivo_alternativo, registrado_por, hash_anterior, hash_registro)
    on public.checadas to anon;
grant insert (id, checada_id, numero_empleado, curp, fecha_afectada, tipo_incidencia, valor_ajustado, motivo,
              autorizado_por, fecha_hora, hash_anterior, hash_registro, dispositivo_id)
    on public.correcciones to anon;
grant insert (id, fecha_hora, numero_empleado, curp, nombre_empleado, fecha_afectada, checada_id, mensaje,
              estado, respuesta, respondido_por, respondido_en)
    on public.aclaraciones to anon;

-- 4. Registro de equipos: se agregan columnas, sin exigir aprobación todavía.
alter table public.dispositivos add column if not exists aprobado boolean not null default false;
alter table public.dispositivos add column if not exists aprobado_en timestamptz;
alter table public.dispositivos add column if not exists aprobado_por uuid references auth.users (id);
alter table public.dispositivos add column if not exists nombre text;
alter table public.dispositivos add column if not exists solicitado_en timestamptz not null default now();
comment on column public.dispositivos.aprobado is 'true cuando RRHH aprueba el equipo en «Asistencia en vivo».';

-- Los equipos que ya avisaron antes de esta migración se consideran aprobados,
-- para no cortar a una tienda que ya esté usando v1.0.6.
update public.dispositivos set aprobado = true, aprobado_en = now() where not aprobado;

-- Un equipo (anon) nunca puede aprobarse solo ni cambiar la aprobación.
create or replace function privado.proteger_aprobacion_dispositivo()
returns trigger
language plpgsql
security invoker
set search_path = ''
as $$
begin
    if current_user = 'anon' then
        if tg_op = 'INSERT' then
            new.aprobado := false;
            new.aprobado_en := null;
            new.aprobado_por := null;
        else
            new.aprobado := old.aprobado;
            new.aprobado_en := old.aprobado_en;
            new.aprobado_por := old.aprobado_por;
            new.nombre := old.nombre;
        end if;
    elsif tg_op = 'UPDATE' and new.aprobado and not old.aprobado then
        new.aprobado_en := now();
        new.aprobado_por := (select auth.uid());
    end if;
    return new;
end;
$$;
revoke all on function privado.proteger_aprobacion_dispositivo() from public, anon, authenticated;
drop trigger if exists trg_dispositivos_aprobacion on public.dispositivos;
create trigger trg_dispositivos_aprobacion before insert or update on public.dispositivos
    for each row execute function privado.proteger_aprobacion_dispositivo();

-- RRHH aprueba o revoca equipos (solo la columna aprobado; nombre opcional).
grant update (aprobado, nombre) on public.dispositivos to authenticated;
create policy dispositivos_aprobacion_rrhh on public.dispositivos
    for update to authenticated
    using ((select privado.es_rrhh()))
    with check ((select privado.es_rrhh()));
