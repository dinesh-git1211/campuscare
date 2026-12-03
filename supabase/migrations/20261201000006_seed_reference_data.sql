-- =============================================================================
-- CampusCare M1 / 06 — Reference data: 1 university + 6 service departments
-- =============================================================================
-- Required before any student can register (the signup trigger reads this row).
-- The values below are PLACEHOLDERS. Swap them with a one-off statement in the
-- Supabase SQL editor (see supabase/README.md), not by editing history here:
--
--   update public.institutions
--      set name = 'Your University', email_domain = 'youruni.edu.in'
--    where code = 'DEMO-UNI';
-- =============================================================================

insert into public.institutions (name, code, email_domain)
values ('Demo University (placeholder)', 'DEMO-UNI', 'university.edu.in')
on conflict (code) do nothing;

insert into public.departments (institution_id, name, description)
select i.id, d.name, d.description
from public.institutions i
cross join (values
  ('Electrical',      'Ceiling fans, tube lights, switches, power sockets, tripping MCBs, classroom AC power supply.'),
  ('IT / Networking', 'Campus Wi-Fi, LAN ports, routers, computer lab internet, university login/portal connectivity.'),
  ('Plumbing',        'Leaking taps, burst or dripping pipes, blocked washroom drains, water coolers, flush tanks.'),
  ('Housekeeping',    'Uncleaned classrooms or washrooms, overflowing dustbins, corridor litter, pest or sanitation issues.'),
  ('Infrastructure',  'Broken desks/benches, damaged doors, shattered window glass, roof leakage, cracked floor tiles, stairs.'),
  ('Equipment',       'Classroom projectors, smart boards, lab instruments/microscopes, printers, library or sports equipment.')
) as d(name, description)
where i.code = 'DEMO-UNI'
on conflict (institution_id, name) do nothing;
