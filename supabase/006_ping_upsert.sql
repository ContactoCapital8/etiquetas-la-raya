-- 006_ping_upsert
-- El upsert (INSERT ... ON CONFLICT DO UPDATE) exige permiso UPDATE sobre la tabla.
-- Se concede UPDATE completo en dispositivos (solo guarda equipo, sucursal y hora de conexión)
-- y un trigger impide cambiar el identificador del equipo.
grant update on public.dispositivos to anon;

create or replace function privado.proteger_dispositivo()
returns trigger
language plpgsql
security invoker
set search_path = ''
as $$
begin
    if new.dispositivo_id is distinct from old.dispositivo_id then
        raise exception 'No se puede cambiar el identificador del equipo.' using errcode = 'insufficient_privilege';
    end if;
    return new;
end;
$$;
revoke all on function privado.proteger_dispositivo() from public, anon, authenticated;
create trigger trg_dispositivos_id before update on public.dispositivos
    for each row execute function privado.proteger_dispositivo();
