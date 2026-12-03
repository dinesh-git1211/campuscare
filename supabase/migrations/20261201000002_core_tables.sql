-- =============================================================================
-- CampusCare M1 / 02 — Core tables, constraints, indexes (9 normalized tables)
-- =============================================================================
-- Labels (categories, priorities, statuses) are the exact strings used by the
-- SRS across UI, DB, API and ML CSV.
--
-- Cross-tenant integrity: composite FKs (id, institution_id) make it impossible
-- for a profile/complaint to point at a user or department of another institution.
-- =============================================================================

-- 1. institutions -------------------------------------------------------------
create table public.institutions (
  id            uuid primary key default gen_random_uuid(),
  name          varchar(150) not null,
  code          varchar(30)  not null,
  email_domain  varchar(100) not null,
  is_active     boolean      not null default true,
  created_at    timestamptz  not null default now(),
  constraint institutions_code_key unique (code),
  constraint institutions_email_domain_chk
    check (email_domain = lower(email_domain)
           and email_domain !~ '[@[:space:]]'
           and position('.' in email_domain) > 1)
);
comment on column public.institutions.email_domain is
  'Allowed student email domain, lowercase, no @ (e.g. university.edu.in). Enforced by the auth.users signup trigger.';

-- 2. users --------------------------------------------------------------------
create table public.users (
  id                    uuid primary key references auth.users (id) on delete cascade,
  institution_id        uuid         not null references public.institutions (id),
  full_name             varchar(120) not null,
  email                 varchar(150) not null,
  role                  varchar(30)  not null,
  is_active             boolean      not null default true,
  is_verified           boolean      not null default false,
  must_change_password  boolean      not null default false,
  created_at            timestamptz  not null default now(),
  constraint users_email_key            unique (email),
  constraint users_id_institution_key   unique (id, institution_id),
  constraint users_role_chk
    check (role in ('student', 'staff', 'university_admin', 'platform_admin')),
  constraint users_email_lower_chk      check (email = lower(email)),
  constraint users_full_name_chk        check (length(btrim(full_name)) > 0)
);
comment on column public.users.is_verified is
  'TRUE once the email is confirmed in Supabase Auth, or an Admin approved the account (SMTP-off fallback). Unverified users get no access.';

-- 3. departments --------------------------------------------------------------
create table public.departments (
  id              uuid primary key default gen_random_uuid(),
  institution_id  uuid         not null references public.institutions (id),
  name            varchar(80)  not null,
  description     text,
  is_active       boolean      not null default true,
  constraint departments_institution_name_key unique (institution_id, name),
  constraint departments_id_institution_key   unique (id, institution_id),
  -- 1-to-1 with the six complaint categories (SRS 8.1)
  constraint departments_name_chk
    check (name in ('Electrical', 'IT / Networking', 'Plumbing',
                    'Housekeeping', 'Infrastructure', 'Equipment'))
);

-- 4. student_profiles ---------------------------------------------------------
create table public.student_profiles (
  user_id            uuid         primary key,
  institution_id     uuid         not null,
  enrollment_number  varchar(50)  not null,
  programme          varchar(100) not null,
  semester           int,
  constraint student_profiles_user_fk
    foreign key (user_id, institution_id)
    references public.users (id, institution_id) on delete cascade,
  constraint student_profiles_enrollment_key unique (institution_id, enrollment_number),
  constraint student_profiles_enrollment_chk
    check (length(enrollment_number) > 0 and enrollment_number = upper(btrim(enrollment_number))),
  constraint student_profiles_programme_chk check (length(btrim(programme)) > 0),
  constraint student_profiles_semester_chk  check (semester is null or semester between 1 and 12)
);

-- 5. staff_profiles -----------------------------------------------------------
create table public.staff_profiles (
  user_id         uuid        primary key,
  institution_id  uuid        not null,
  department_id   uuid        not null,
  staff_code      varchar(50) not null,
  constraint staff_profiles_user_fk
    foreign key (user_id, institution_id)
    references public.users (id, institution_id) on delete cascade,
  constraint staff_profiles_department_fk
    foreign key (department_id, institution_id)
    references public.departments (id, institution_id),
  constraint staff_profiles_staff_code_key unique (institution_id, staff_code),
  constraint staff_profiles_staff_code_chk check (length(btrim(staff_code)) > 0)
);

-- 6. complaints ---------------------------------------------------------------
-- Intentionally NO assigned_staff_id: `assignments` is the single source of truth.
create table public.complaints (
  id                  uuid primary key default gen_random_uuid(),
  institution_id      uuid         not null references public.institutions (id),
  student_id          uuid         not null,
  department_id       uuid,                          -- derived from final_category on Admin review
  title               varchar(150) not null,
  description         text         not null,
  building            varchar(80)  not null,
  room_detail         varchar(100) not null,
  image_url           text,                          -- protected Storage object PATH, never a public URL
  predicted_category  varchar(50)  not null,         -- immutable AI output (or 'Unclassified')
  ai_confidence       numeric(4,3),                  -- immutable; NULL when 'Unclassified'
  final_category      varchar(50),                   -- NULL until Admin review
  suggested_priority  varchar(20)  not null,         -- immutable rule-engine output
  final_priority      varchar(20),                   -- NULL until Admin review
  status              varchar(30)  not null default 'Submitted',
  created_at          timestamptz  not null default now(),
  updated_at          timestamptz  not null default now(),

  constraint complaints_student_fk
    foreign key (student_id, institution_id)
    references public.users (id, institution_id),
  constraint complaints_department_fk
    foreign key (department_id, institution_id)
    references public.departments (id, institution_id),   -- skipped while department_id IS NULL

  constraint complaints_title_chk       check (length(btrim(title)) > 0),
  constraint complaints_description_chk check (length(btrim(description)) > 0),
  constraint complaints_room_detail_chk check (length(btrim(room_detail)) > 0),
  constraint complaints_building_chk
    check (building in ('Academic Block A', 'Academic Block B', 'Lab Block', 'Library',
                        'Admin Block', 'Hostel', 'Cafeteria', 'Sports Complex', 'Campus Grounds')),
  constraint complaints_predicted_category_chk
    check (predicted_category in ('Electrical', 'IT / Networking', 'Plumbing', 'Housekeeping',
                                  'Infrastructure', 'Equipment', 'Unclassified')),
  constraint complaints_final_category_chk
    check (final_category is null
           or final_category in ('Electrical', 'IT / Networking', 'Plumbing', 'Housekeeping',
                                 'Infrastructure', 'Equipment')),
  constraint complaints_ai_confidence_chk
    check (ai_confidence is null or ai_confidence between 0 and 1),
  constraint complaints_unclassified_conf_chk
    check (predicted_category <> 'Unclassified' or ai_confidence is null),
  constraint complaints_suggested_priority_chk
    check (suggested_priority in ('Low', 'Medium', 'High', 'Critical')),
  constraint complaints_final_priority_chk
    check (final_priority is null or final_priority in ('Low', 'Medium', 'High', 'Critical')),
  constraint complaints_status_chk
    check (status in ('Submitted', 'Under Review', 'Assigned', 'In Progress',
                      'Resolved', 'Closed', 'Rejected')),
  -- Once a ticket has been assigned it must carry the Admin's confirmed decisions.
  constraint complaints_reviewed_before_assignment_chk
    check (status in ('Submitted', 'Under Review', 'Rejected')
           or (final_category is not null and final_priority is not null and department_id is not null))
);

-- 7. assignments --------------------------------------------------------------
create table public.assignments (
  id            uuid primary key default gen_random_uuid(),
  complaint_id  uuid        not null references public.complaints (id),
  staff_id      uuid        not null references public.users (id),
  assigned_by   uuid        not null references public.users (id),
  is_active     boolean     not null default true,
  assigned_at   timestamptz not null default now()
);
-- At most ONE active assignee per complaint.
create unique index uq_assignments_one_active
  on public.assignments (complaint_id) where is_active = true;

-- 8. status_history -----------------------------------------------------------
create table public.status_history (
  id            uuid primary key default gen_random_uuid(),
  complaint_id  uuid        not null references public.complaints (id),
  changed_by    uuid        not null references public.users (id),
  old_status    varchar(30),                         -- NULL only for the initial 'Submitted' row
  new_status    varchar(30) not null,
  remarks       text,
  created_at    timestamptz not null default now(),
  constraint status_history_old_status_chk
    check (old_status is null
           or old_status in ('Submitted', 'Under Review', 'Assigned', 'In Progress',
                             'Resolved', 'Closed', 'Rejected')),
  constraint status_history_new_status_chk
    check (new_status in ('Submitted', 'Under Review', 'Assigned', 'In Progress',
                          'Resolved', 'Closed', 'Rejected')),
  -- Mandatory resolution note / rejection reason
  constraint status_history_remarks_required_chk
    check (new_status not in ('Resolved', 'Rejected')
           or (remarks is not null and length(btrim(remarks)) > 0))
);

-- 9. feedback -----------------------------------------------------------------
create table public.feedback (
  id            uuid primary key default gen_random_uuid(),
  complaint_id  uuid        not null references public.complaints (id),
  student_id    uuid        not null references public.users (id),
  rating        smallint    not null,
  comment       text,
  created_at    timestamptz not null default now(),
  constraint feedback_complaint_key unique (complaint_id),            -- max 1 per complaint
  constraint feedback_rating_chk    check (rating between 1 and 5)
);

-- Indexes (beyond PK / UNIQUE) ------------------------------------------------
create index idx_users_institution              on public.users (institution_id);
create index idx_complaints_institution_status  on public.complaints (institution_id, status);
create index idx_complaints_student_created     on public.complaints (student_id, created_at desc);
create index idx_complaints_institution_cat     on public.complaints (institution_id, final_category);
create index idx_assignments_staff_active       on public.assignments (staff_id, is_active);
create index idx_assignments_complaint          on public.assignments (complaint_id);
create index idx_status_history_complaint       on public.status_history (complaint_id, created_at);
create index idx_staff_profiles_department      on public.staff_profiles (department_id);
