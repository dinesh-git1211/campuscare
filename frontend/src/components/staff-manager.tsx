"use client";

import { Fragment, useEffect, useRef, useState } from "react";
import { StaffForm, type StaffValues } from "@/components/staff-form";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import type { Department, Staff, StaffCreated } from "@/lib/admin-types";
import { apiCall } from "@/lib/api-client";

type Panel = { kind: "add" } | { kind: "edit" | "toggle"; id: string } | null;
type Created = { name: string; email: string; password: string };

const byName = (a: Staff, b: Staff) => a.full_name.localeCompare(b.full_name, undefined, { sensitivity: "base" });

function Cell({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <td role="cell" className="block break-words py-0.5 md:table-cell md:px-3 md:py-3 md:align-top">
      <span className="font-medium md:hidden">{label}: </span>
      {children}
    </td>
  );
}

export function StaffManager({ initial, departments }: { initial: Staff[]; departments: Department[] }) {
  const [staff, setStaff] = useState(initial);
  const [panel, setPanel] = useState<Panel>(null);
  const [created, setCreated] = useState<Created | null>(null);
  const [copyMsg, setCopyMsg] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [toggleError, setToggleError] = useState<string | null>(null);
  const trigger = useRef<HTMLElement | null>(null);
  const alertRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (created) alertRef.current?.focus(); // the password appears once: make sure it is noticed
  }, [created]);

  function open(next: Panel, e: React.MouseEvent<HTMLElement>) {
    trigger.current = e.currentTarget;
    setToggleError(null);
    setPanel(next);
  }
  function close() {
    setPanel(null);
    trigger.current?.focus(); // give keyboard users their place back
  }
  function replace(s: Staff) {
    setStaff((l) => l.map((x) => (x.id === s.id ? s : x)).sort(byName));
  }

  async function create(v: StaffValues): Promise<string | null> {
    const r = await apiCall<StaffCreated>("/api/staff", { method: "POST", body: JSON.stringify(v) });
    if (!r.ok) return r.message;
    const { temporary_password, ...member } = r.data;
    setStaff((l) => [...l, member].sort(byName));
    setCreated({ name: member.full_name, email: member.email, password: temporary_password });
    setCopyMsg("");
    setNotice("");
    setPanel(null);
    return null;
  }

  async function edit(s: Staff, v: StaffValues): Promise<string | null> {
    const body: Partial<StaffValues> = {};
    if (v.full_name !== s.full_name) body.full_name = v.full_name;
    if (v.department_id !== s.department_id) body.department_id = v.department_id;
    if (v.staff_code !== s.staff_code) body.staff_code = v.staff_code;
    if (Object.keys(body).length === 0) {
      close();
      return null;
    }
    const r = await apiCall<Staff>(`/api/staff/${s.id}`, { method: "PATCH", body: JSON.stringify(body) });
    if (!r.ok) return r.message;
    replace(r.data);
    setNotice(`${r.data.full_name} updated.`);
    close();
    return null;
  }

  async function toggle(s: Staff) {
    setBusy(true);
    setToggleError(null);
    const r = await apiCall<Staff>(`/api/staff/${s.id}`, { method: "PATCH", body: JSON.stringify({ is_active: !s.is_active }) });
    setBusy(false);
    if (!r.ok) return setToggleError(r.message);
    replace(r.data);
    setNotice(`${s.full_name} ${s.is_active ? "deactivated" : "reactivated"}.`);
    close();
  }

  async function copy() {
    try {
      await navigator.clipboard.writeText(created?.password ?? "");
      setCopyMsg("Copied.");
    } catch {
      setCopyMsg("Could not copy automatically. Select the password and copy it yourself.");
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="space-y-1">
          <h1 className="text-2xl font-semibold leading-tight">Staff</h1>
          <p className="text-sm text-muted-foreground">Maintenance staff who receive complaints.</p>
        </div>
        <Button type="button" className="h-11" aria-expanded={panel?.kind === "add"} onClick={(e) => open({ kind: "add" }, e)}>
          Add staff
        </Button>
      </div>

      {created && (
        <Alert ref={alertRef} tabIndex={-1} className="border-primary">
          <AlertTitle>Account created for {created.name}</AlertTitle>
          <AlertDescription className="space-y-2 text-foreground">
            <p>
              Email: <span className="break-all">{created.email}</span>
            </p>
            <p>
              Temporary password:{" "}
              <code className="break-all rounded bg-muted px-1.5 py-0.5 font-mono select-all">{created.password}</code>
            </p>
            <p>Copy it now. It cannot be shown again. They must choose a new password when they first sign in.</p>
            <div className="flex flex-wrap gap-2">
              <Button type="button" className="h-11" onClick={copy}>
                Copy password
              </Button>
              <Button type="button" variant="outline" className="h-11" onClick={() => setCreated(null)}>
                I have saved it
              </Button>
            </div>
            <p role="status" className="min-h-5">
              {copyMsg}
            </p>
          </AlertDescription>
        </Alert>
      )}

      {panel?.kind === "add" && (
        <section aria-labelledby="add-title" className="rounded-xl bg-card p-4 ring-1 ring-foreground/10">
          <h2 id="add-title" className="mb-3 text-lg font-semibold">
            Add staff
          </h2>
          <StaffForm departments={departments} onSubmit={create} onCancel={close} />
        </section>
      )}

      <p role="status" className="min-h-5 text-sm text-muted-foreground">
        {notice}
      </p>

      {staff.length === 0 ? (
        <p className="text-sm">No staff accounts yet. Use “Add staff” to create the first one.</p>
      ) : (
        <div className="overflow-x-auto md:rounded-xl md:bg-card md:ring-1 md:ring-foreground/10">
          <table role="table" className="block w-full text-sm md:table">
            <thead className="hidden md:table-header-group">
              <tr className="border-b text-left">
                {["Name", "Email", "Department", "Staff code", "Status", "Actions"].map((h) => (
                  <th key={h} scope="col" className="px-3 py-2 font-medium">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody role="rowgroup" className="block md:table-row-group">
              {staff.map((s) => (
                <Fragment key={s.id}>
                  <tr
                    role="row"
                    className="mb-3 block rounded-xl bg-card p-3 ring-1 ring-foreground/10 md:mb-0 md:table-row md:rounded-none md:bg-transparent md:p-0 md:ring-0 md:border-b"
                  >
                    <td role="cell" className="block break-words text-base font-semibold md:table-cell md:px-3 md:py-3 md:align-top md:text-sm">
                      {s.full_name}
                    </td>
                    <Cell label="Email">{s.email}</Cell>
                    <Cell label="Department">{s.department_name}</Cell>
                    <Cell label="Staff code">{s.staff_code}</Cell>
                    <Cell label="Status">
                      <span
                        className={`rounded-md px-2 py-0.5 text-xs font-medium ${
                          s.is_active ? "bg-secondary text-secondary-foreground" : "border border-destructive text-destructive"
                        }`}
                      >
                        {s.is_active ? "Active" : "Inactive"}
                      </span>
                      {s.must_change_password && <span className="ml-2 text-xs text-muted-foreground">Password change pending</span>}
                    </Cell>
                    <td role="cell" className="block pt-2 md:table-cell md:px-3 md:py-3 md:align-top">
                      <div className="flex flex-wrap gap-2">
                        <Button
                          type="button"
                          variant="outline"
                          className="h-11"
                          aria-label={`Edit ${s.full_name}`}
                          aria-expanded={panel?.kind === "edit" && panel.id === s.id}
                          onClick={(e) => open({ kind: "edit", id: s.id }, e)}
                        >
                          Edit
                        </Button>
                        <Button
                          type="button"
                          variant="outline"
                          className="h-11"
                          aria-label={`${s.is_active ? "Deactivate" : "Reactivate"} ${s.full_name}`}
                          aria-expanded={panel?.kind === "toggle" && panel.id === s.id}
                          onClick={(e) => open({ kind: "toggle", id: s.id }, e)}
                        >
                          {s.is_active ? "Deactivate" : "Reactivate"}
                        </Button>
                      </div>
                    </td>
                  </tr>
                  {panel && panel.kind !== "add" && panel.id === s.id && (
                    <tr role="row" className="mb-3 block rounded-xl border-l-4 border-primary bg-card p-3 ring-1 ring-foreground/10 md:mb-0 md:table-row md:rounded-none md:ring-0">
                      <td role="cell" colSpan={6} className="block md:table-cell md:p-4">
                        {panel.kind === "edit" ? (
                          <section aria-label={`Edit ${s.full_name}`}>
                            <StaffForm staff={s} departments={departments} onSubmit={(v) => edit(s, v)} onCancel={close} />
                          </section>
                        ) : (
                          <div role="group" aria-label={`Confirm ${s.is_active ? "deactivating" : "reactivating"} ${s.full_name}`} className="max-w-xl space-y-3">
                            <p className="text-sm">
                              {s.is_active
                                ? `${s.full_name} will be blocked from signing in and lose access straight away. You can reactivate them later.`
                                : `${s.full_name} will be able to sign in again with their current password.`}
                            </p>
                            {toggleError && (
                              <Alert variant="destructive">
                                <AlertDescription>{toggleError}</AlertDescription>
                              </Alert>
                            )}
                            <div className="flex flex-wrap gap-2">
                              <Button
                                type="button"
                                variant={s.is_active ? "destructive" : "default"}
                                className="h-11"
                                disabled={busy}
                                aria-busy={busy}
                                onClick={() => toggle(s)}
                              >
                                {busy ? "Saving…" : s.is_active ? "Yes, deactivate" : "Yes, reactivate"}
                              </Button>
                              <Button type="button" variant="outline" className="h-11" disabled={busy} onClick={close}>
                                Cancel
                              </Button>
                            </div>
                          </div>
                        )}
                      </td>
                    </tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
