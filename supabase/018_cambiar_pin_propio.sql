-- 018_cambiar_pin_propio
-- El empleado cambia su PIN solo si conoce el actual. La tienda (anon) ya no puede
-- cambiar el PIN de alguien sin ese dato.

create table if not exists privado.pin_secreto (
    id boolean primary key default true check (id),
    secreto bytea not null
);
insert into privado.pin_secreto (id, secreto)
values (true, extensions.gen_random_bytes(32))
on conflict (id) do nothing;
revoke all on privado.pin_secreto from public, anon, authenticated;

alter table public.empleados add column if not exists pin_huella text;
revoke select (pin_huella) on public.empleados from anon, authenticated;

create or replace function privado.pbkdf2_sha256(p_pin text, p_sal bytea, p_vueltas integer)
returns bytea
language plpgsql
immutable
set search_path = ''
as $$
declare
    u bytea;
    t bytea;
    i integer;
begin
    u := extensions.hmac(p_sal || decode('00000001','hex'), convert_to(p_pin, 'UTF8'), 'sha256');
    t := u;
    for i in 2..p_vueltas loop
        u := extensions.hmac(u, convert_to(p_pin, 'UTF8'), 'sha256');
        t := int8send((('x' || encode(substring(t from 1 for 8), 'hex'))::bit(64) # ('x' || encode(substring(u from 1 for 8), 'hex'))::bit(64))::bigint)
          || int8send((('x' || encode(substring(t from 9 for 8), 'hex'))::bit(64) # ('x' || encode(substring(u from 9 for 8), 'hex'))::bit(64))::bigint)
          || int8send((('x' || encode(substring(t from 17 for 8), 'hex'))::bit(64) # ('x' || encode(substring(u from 17 for 8), 'hex'))::bit(64))::bigint)
          || int8send((('x' || encode(substring(t from 25 for 8), 'hex'))::bit(64) # ('x' || encode(substring(u from 25 for 8), 'hex'))::bit(64))::bigint);
    end loop;
    return t;
end;
$$;
revoke all on function privado.pbkdf2_sha256(text, bytea, integer) from public, anon, authenticated;

create or replace function privado.huella_pin(p_pin text)
returns text
language sql
stable
security definer
set search_path = ''
as $$
    select encode(extensions.hmac(convert_to(p_pin, 'UTF8'), s.secreto, 'sha256'), 'hex')
    from privado.pin_secreto s where s.id;
$$;
revoke all on function privado.huella_pin(text) from public, anon, authenticated;

create or replace function privado.guardar_huella_pin()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
    -- Si el PIN cambia por la vía anterior, la huella deja de servir hasta el siguiente cambio propio.
    if new.pin_hash is distinct from old.pin_hash then
        new.pin_huella := null;
    end if;
    return new;
end;
$$;
revoke all on function privado.guardar_huella_pin() from public, anon, authenticated;
drop trigger if exists trg_empleados_huella_pin on public.empleados;
create trigger trg_empleados_huella_pin
before update of pin_hash on public.empleados
for each row execute function privado.guardar_huella_pin();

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

    select * into v_emp
    from public.empleados e
    where e.numero_empleado = btrim(p_numero_empleado)
      and e.sucursal_clave = v_suc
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
    -- PIN anterior sin huella: se compara con su hash, solo entre quienes aún no tienen huella.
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
           actualizado_en = now()
     where id = v_emp.id;
    return 'ok';
end;
$$;
revoke all on function public.cambiar_pin_propio(uuid, text, text, text) from public, authenticated;
grant execute on function public.cambiar_pin_propio(uuid, text, text, text) to anon;

-- La vía anterior no pide el PIN actual, así que la tienda ya no puede usarla.
revoke execute on function public.cambiar_pin_tienda(uuid, text, text, text, integer) from anon;
