-- 011_corregir_rol_en_triggers
-- Los triggers SECURITY DEFINER corren como el dueño, así que current_user nunca es 'anon'
-- ni 'authenticated'. Se usa el rol del JWT (auth.role()).

create or replace function privado.exigir_dispositivo_aprobado()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
    if (select auth.role()) = 'anon' and not exists (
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

create or replace function privado.correccion_autorizado_por()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
    if (select auth.role()) = 'authenticated' then
        select coalesce(u.email, (select auth.uid())::text) into new.autorizado_por
        from auth.users u where u.id = (select auth.uid());
        if new.autorizado_por is null then
            new.autorizado_por := (select auth.uid())::text;
        end if;
    end if;
    return new;
end;
$$;
