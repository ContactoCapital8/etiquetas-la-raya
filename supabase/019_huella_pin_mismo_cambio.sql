-- 019_huella_pin_mismo_cambio
-- El cambio propio guarda la huella en la misma actualización del hash.
-- Solo se borra la huella si el hash cambia y la huella no viene nueva.
create or replace function privado.guardar_huella_pin()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
    if new.pin_hash is distinct from old.pin_hash
       and new.pin_huella is not distinct from old.pin_huella then
        new.pin_huella := null;
    end if;
    return new;
end;
$$;
