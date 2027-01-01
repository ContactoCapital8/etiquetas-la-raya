-- 007_on_conflict_correcciones_aclaraciones
-- Igual que en checadas: INSERT ... ON CONFLICT (id) DO NOTHING exige permiso SELECT.
-- anon recibe SELECT solo sobre la columna id (ningún otro dato).
grant select (id) on public.correcciones to anon;
grant select (id) on public.aclaraciones to anon;
create policy correcciones_conflicto_tienda on public.correcciones
    for select to anon using (true);
create policy aclaraciones_conflicto_tienda on public.aclaraciones
    for select to anon using (true);
