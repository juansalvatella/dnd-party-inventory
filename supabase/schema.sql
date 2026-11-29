-- Documentació de l'esquema ja aplicat al projecte Supabase.
-- No cal tornar-lo a executar: les taules, les polítiques i les dades d'exemple ja hi són.

create table public.items (
  id bigint generated always as identity primary key,
  name text not null,
  quantity int not null check (quantity >= 0),
  weight_lb numeric not null default 0,
  value_gp numeric not null default 0,
  notes text not null default '',
  is_magic boolean not null default false,
  requires_attunement boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table public.purse (
  id smallint primary key check (id = 1),
  cp int not null default 0 check (cp >= 0),
  sp int not null default 0 check (sp >= 0),
  ep int not null default 0 check (ep >= 0),
  gp int not null default 0 check (gp >= 0),
  pp int not null default 0 check (pp >= 0),
  updated_at timestamptz not null default now()
);

create table public.history (
  id bigint generated always as identity primary key,
  who text not null default '',
  action text not null,
  details text not null default '',
  created_at timestamptz not null default now()
);

alter table public.items enable row level security;
alter table public.purse enable row level security;
alter table public.history enable row level security;

-- La clau publicable del frontend actua com a rol anon.
grant select, insert, update, delete on public.items to anon;
grant select, update on public.purse to anon;
grant select, insert on public.history to anon;

create policy items_anon_all on public.items
  for all to anon using (true) with check (true);

create policy purse_anon_select on public.purse
  for select to anon using (true);

create policy purse_anon_update on public.purse
  for update to anon using (true) with check (true);

create policy history_anon_select on public.history
  for select to anon using (true);

create policy history_anon_insert on public.history
  for insert to anon with check (true);

alter publication supabase_realtime add table public.items;
alter publication supabase_realtime add table public.purse;
alter publication supabase_realtime add table public.history;

-- Fila única de monedes, ja inserida: id = 1.
-- Els objectes d'exemple també estan inserits.
insert into public.purse (id, cp, sp, ep, gp, pp)
values (1, 15, 22, 4, 36, 1)
on conflict (id) do nothing;
