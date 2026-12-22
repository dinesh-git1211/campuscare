// Shape of GET/PATCH /api/departments
export type Department = {
    id: string;
    name: string;
    description: string | null;
    is_active: boolean;
    staff_count: number; // active staff only
};

// Shape of GET/PATCH /api/staff
export type Staff = {
    id: string;
    full_name: string;
    email: string;
    is_active: boolean;
    must_change_password: boolean;
    staff_code: string;
    department_id: string;
    department_name: string;
};

// POST /api/staff answers once with the temporary password
export type StaffCreated = Staff & { temporary_password: string };
