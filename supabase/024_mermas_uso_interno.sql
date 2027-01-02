-- 024: mermas y uso interno en la nube, solo para revisión de RRHH.
-- Las tiendas (equipos aprobados) solo insertan. Nada se actualiza ni se borra.
-- Si un registro se confirma después, o se le agrega una observación,
-- eso se sube como un evento nuevo (solo inserción).

create table if not exists public.movimientos_tienda (
    id uuid primary key,
    dispositivo_id text not null,
    tipo text not null check (tipo in ('MERMA', 'USO_INTERNO')),
    sucursal_clave text not null references public.sucursales(clave),
    sucursal text not null check (length(sucursal) between 1 and 120),
    codigo text not null check (length(codigo) <= 80),
    nombre_producto text not null check (length(nombre_producto) between 1 and 200),
    cantidad numeric not null check (cantidad > 0),
    peso_kg numeric check (peso_kg is null or peso_kg >= 0),
    motivo text not null default '' check (length(motivo) <= 500),
    colaborador text not null check (length(colaborador) between 1 and 160),
    fecha_hora timestamptz not null,
    estado text not null default 'Pendiente' check (estado in ('Pendiente', 'Confirmado')),
    confirmado_por text check (confirmado_por is null or length(confirmado_por) <= 160),
    confirmado_en timestamptz,
    recibido_en timestamptz not null default now(),
    check (
        (estado = 'Pendiente' and confirmado_por is null and confirmado_en is null)
        or (estado = 'Confirmado' and confirmado_por is not null and confirmado_en is not null)
    )
);

create table if not exists public.movimientos_tienda_eventos (
    id uuid primary key,
    dispositivo_id text not null,
    movimiento_id uuid not null references public.movimientos_tienda(id),
    sucursal_clave text not null references public.sucursales(clave),
    tipo_evento text not null check (tipo_evento in ('CONFIRMACION', 'OBSERVACION')),
    fecha_hora timestamptz not null,
    autor text not null check (length(autor) between 1 and 160),
    texto text check (texto is null or length(texto) <= 1000),
    recibido_en timestamptz not null default now(),
    check (
        (tipo_evento = 'OBSERVACION' and texto is not null and length(trim(texto)) > 0)
        or (tipo_evento = 'CONFIRMACION' and texto is null)
    )
);

create index if not exists movimientos_tienda_sucursal_fecha_idx
    on public.movimientos_tienda (sucursal_clave, fecha_hora);
create index if not exists movimientos_tienda_tipo_fecha_idx
    on public.movimientos_tienda (tipo, fecha_hora);
create index if not exists movimientos_tienda_eventos_mov_idx
    on public.movimientos_tienda_eventos (movimiento_id, fecha_hora);

-- El evento solo lo puede agregar el mismo equipo que subió el registro.
create or replace function privado.exigir_evento_del_mismo_equipo()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
    if not exists (
        select 1 from public.movimientos_tienda m
        where m.id = new.movimiento_id
          and m.dispositivo_id = new.dispositivo_id
    ) then
        raise exception 'El evento no corresponde a un registro de este equipo.'
            using errcode = 'insufficient_privilege';
    end if;
    return new;
end;
$$;

revoke all on function privado.exigir_evento_del_mismo_equipo() from public, anon, authenticated;

drop trigger if exists trg_movimientos_tienda_dispositivo on public.movimientos_tienda;
create trigger trg_movimientos_tienda_dispositivo
before insert on public.movimientos_tienda
for each row execute function privado.exigir_dispositivo_aprobado();

drop trigger if exists trg_movimientos_tienda_recibido on public.movimientos_tienda;
create trigger trg_movimientos_tienda_recibido
before insert on public.movimientos_tienda
for each row execute function privado.fijar_recibido_en();

drop trigger if exists trg_movimientos_tienda_no_update on public.movimientos_tienda;
create trigger trg_movimientos_tienda_no_update
before update on public.movimientos_tienda
for each row execute function public.bloquear_modificacion();

drop trigger if exists trg_movimientos_tienda_no_delete on public.movimientos_tienda;
create trigger trg_movimientos_tienda_no_delete
before delete on public.movimientos_tienda
for each row execute function public.bloquear_modificacion();

drop trigger if exists trg_movimientos_tienda_no_truncate on public.movimientos_tienda;
create trigger trg_movimientos_tienda_no_truncate
before truncate on public.movimientos_tienda
for each statement execute function public.bloquear_modificacion();

drop trigger if exists trg_mov_eventos_dispositivo on public.movimientos_tienda_eventos;
create trigger trg_mov_eventos_dispositivo
before insert on public.movimientos_tienda_eventos
for each row execute function privado.exigir_dispositivo_aprobado();

drop trigger if exists trg_mov_eventos_mismo_equipo on public.movimientos_tienda_eventos;
create trigger trg_mov_eventos_mismo_equipo
before insert on public.movimientos_tienda_eventos
for each row execute function privado.exigir_evento_del_mismo_equipo();

drop trigger if exists trg_mov_eventos_recibido on public.movimientos_tienda_eventos;
create trigger trg_mov_eventos_recibido
before insert on public.movimientos_tienda_eventos
for each row execute function privado.fijar_recibido_en();

drop trigger if exists trg_mov_eventos_no_update on public.movimientos_tienda_eventos;
create trigger trg_mov_eventos_no_update
before update on public.movimientos_tienda_eventos
for each row execute function public.bloquear_modificacion();

drop trigger if exists trg_mov_eventos_no_delete on public.movimientos_tienda_eventos;
create trigger trg_mov_eventos_no_delete
before delete on public.movimientos_tienda_eventos
for each row execute function public.bloquear_modificacion();

drop trigger if exists trg_mov_eventos_no_truncate on public.movimientos_tienda_eventos;
create trigger trg_mov_eventos_no_truncate
before truncate on public.movimientos_tienda_eventos
for each statement execute function public.bloquear_modificacion();

alter table public.movimientos_tienda enable row level security;
alter table public.movimientos_tienda_eventos enable row level security;

revoke all on public.movimientos_tienda from public, anon, authenticated;
revoke all on public.movimientos_tienda_eventos from public, anon, authenticated;

grant insert (
    id, dispositivo_id, tipo, sucursal_clave, sucursal, codigo, nombre_producto,
    cantidad, peso_kg, motivo, colaborador, fecha_hora, estado, confirmado_por, confirmado_en
) on public.movimientos_tienda to anon;
grant select (id) on public.movimientos_tienda to anon;

grant insert (
    id, dispositivo_id, movimiento_id, sucursal_clave, tipo_evento, fecha_hora, autor, texto
) on public.movimientos_tienda_eventos to anon;
grant select (id) on public.movimientos_tienda_eventos to anon;

grant select on public.movimientos_tienda to authenticated;
grant select on public.movimientos_tienda_eventos to authenticated;

drop policy if exists movimientos_tienda_insercion_tienda on public.movimientos_tienda;
create policy movimientos_tienda_insercion_tienda
on public.movimientos_tienda for insert to anon
with check (true);

drop policy if exists movimientos_tienda_conflicto_tienda on public.movimientos_tienda;
create policy movimientos_tienda_conflicto_tienda
on public.movimientos_tienda for select to anon
using (true);

drop policy if exists movimientos_tienda_lectura_rrhh on public.movimientos_tienda;
create policy movimientos_tienda_lectura_rrhh
on public.movimientos_tienda for select to authenticated
using ((select privado.es_rrhh()));

drop policy if exists movimientos_tienda_sin_update on public.movimientos_tienda;
create policy movimientos_tienda_sin_update
on public.movimientos_tienda for update to anon, authenticated
using (false) with check (false);

drop policy if exists movimientos_tienda_sin_delete on public.movimientos_tienda;
create policy movimientos_tienda_sin_delete
on public.movimientos_tienda for delete to anon, authenticated
using (false);

drop policy if exists mov_eventos_insercion_tienda on public.movimientos_tienda_eventos;
create policy mov_eventos_insercion_tienda
on public.movimientos_tienda_eventos for insert to anon
with check (true);

drop policy if exists mov_eventos_conflicto_tienda on public.movimientos_tienda_eventos;
create policy mov_eventos_conflicto_tienda
on public.movimientos_tienda_eventos for select to anon
using (true);

drop policy if exists mov_eventos_lectura_rrhh on public.movimientos_tienda_eventos;
create policy mov_eventos_lectura_rrhh
on public.movimientos_tienda_eventos for select to authenticated
using ((select privado.es_rrhh()));

drop policy if exists mov_eventos_sin_update on public.movimientos_tienda_eventos;
create policy mov_eventos_sin_update
on public.movimientos_tienda_eventos for update to anon, authenticated
using (false) with check (false);

drop policy if exists mov_eventos_sin_delete on public.movimientos_tienda_eventos;
create policy mov_eventos_sin_delete
on public.movimientos_tienda_eventos for delete to anon, authenticated
using (false);
