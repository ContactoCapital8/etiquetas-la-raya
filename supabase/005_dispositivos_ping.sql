-- 005_dispositivos_ping
-- Aviso de conexión de cada equipo de tienda, para «Sucursales conectadas» del panel.
create table public.dispositivos (
    dispositivo_id text primary key,
    sucursal_clave text not null references public.sucursales (clave) on update cascade,
    visto_en timestamptz not null default now()
);
comment on table public.dispositivos is 'Última conexión de cada equipo de tienda (ping de sincronización).';
create index dispositivos_sucursal_visto_idx on public.dispositivos (sucursal_clave, visto_en);

alter table public.dispositivos enable row level security;
revoke all on public.dispositivos from anon, authenticated, public;

grant select, insert on public.dispositivos to anon;
grant update (sucursal_clave, visto_en) on public.dispositivos to anon;
create policy dispositivos_lectura_tienda on public.dispositivos for select to anon using (true);
create policy dispositivos_alta_tienda on public.dispositivos for insert to anon with check (true);
create policy dispositivos_ping_tienda on public.dispositivos for update to anon using (true) with check (true);

grant select on public.dispositivos to authenticated;
create policy dispositivos_lectura_rrhh on public.dispositivos for select to authenticated using (true);
