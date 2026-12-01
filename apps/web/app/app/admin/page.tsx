"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Shield, UserPlus } from "lucide-react";
import { useApp } from "@/components/providers";
import { Button, Card, ErrorBanner, Input, Select, StatusBadge } from "@/components/ui/primitives";
import { apiFetch, ApiError } from "@/lib/api";

interface MemberDTO {
  id: string;
  email: string;
  full_name: string;
  role: string;
  status: string;
}

interface RetentionDTO {
  media_retention_days: number;
  derived_retention_days: number;
  audit_retention_days: number;
  auto_purge_enabled: boolean;
}

interface AuditDTO {
  id: string;
  action: string;
  resource_type: string;
  resource_id: string | null;
  created_at: string;
}

export default function AdminPage() {
  const { activeOrgId } = useApp();
  const qc = useQueryClient();
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState("tester");
  const [inviteResult, setInviteResult] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const { data: members } = useQuery({
    queryKey: ["org-members", activeOrgId],
    queryFn: () => apiFetch<MemberDTO[]>(`/organizations/${activeOrgId}/members`),
    enabled: Boolean(activeOrgId),
  });

  const { data: retention } = useQuery({
    queryKey: ["org-retention", activeOrgId],
    queryFn: () => apiFetch<RetentionDTO>(`/organizations/${activeOrgId}/retention`),
    enabled: Boolean(activeOrgId),
  });

  const { data: audits } = useQuery({
    queryKey: ["org-audits", activeOrgId],
    queryFn: () => apiFetch<{ items: AuditDTO[] }>("/audit-logs?page_size=25"),
    enabled: Boolean(activeOrgId),
  });

  const invite = useMutation({
    mutationFn: () =>
      apiFetch<{ invitation_token?: string }>(`/organizations/${activeOrgId}/invitations`, {
        method: "POST",
        body: JSON.stringify({ email: inviteEmail, role: inviteRole }),
      }),
    onSuccess: (res) => {
      setInviteEmail("");
      setErr(null);
      setInviteResult(`Invitation created. Token: ${res.invitation_token || "issued"}`);
    },
    onError: (e) => setErr(e instanceof ApiError ? e.message : "Failed to invite member"),
  });

  const updateRole = useMutation({
    mutationFn: ({ memberId, role }: { memberId: string; role: string }) =>
      apiFetch(`/organizations/${activeOrgId}/members/${memberId}`, {
        method: "PATCH",
        body: JSON.stringify({ role }),
      }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["org-members", activeOrgId] }),
  });

  const togglePurge = useMutation({
    mutationFn: (enabled: boolean) =>
      apiFetch(`/organizations/${activeOrgId}/retention`, {
        method: "PATCH",
        body: JSON.stringify({ auto_purge_enabled: enabled }),
      }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["org-retention", activeOrgId] }),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Organization Administration</h1>
        <p className="text-sm text-muted">
          Manage team roles, invitations, retention policies, and security audit history.
        </p>
      </div>

      {err && <ErrorBanner message={err} />}
      {inviteResult && (
        <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-700 dark:text-emerald-400">
          {inviteResult}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="p-5 space-y-4">
          <h2 className="text-sm font-semibold">Team Members &amp; Roles</h2>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              invite.mutate();
            }}
            className="flex flex-wrap gap-2"
          >
            <Input
              required
              type="email"
              className="flex-1 min-w-[180px]"
              placeholder="teammate@company.com"
              value={inviteEmail}
              onChange={(e) => setInviteEmail(e.target.value)}
            />
            <Select className="w-36" value={inviteRole} onChange={(e) => setInviteRole(e.target.value)}>
              <option value="admin">Admin</option>
              <option value="ba">Business Analyst</option>
              <option value="scrum_master">Scrum Master</option>
              <option value="qa_lead">QA Lead</option>
              <option value="tester">Tester</option>
              <option value="reviewer">Reviewer</option>
              <option value="viewer">Viewer</option>
            </Select>
            <Button type="submit" size="sm">
              <UserPlus className="h-3.5 w-3.5" />
              Invite
            </Button>
          </form>

          <div className="space-y-2">
            {members?.map((m) => (
              <div key={m.id} className="flex items-center justify-between rounded border border-border p-2.5 text-xs">
                <div>
                  <div className="font-medium">{m.full_name}</div>
                  <div className="text-muted">{m.email}</div>
                </div>
                <div className="flex items-center gap-2">
                  <Select
                    className="w-32 h-8 text-xs"
                    disabled={m.role === "owner"}
                    value={m.role}
                    onChange={(e) => updateRole.mutate({ memberId: m.id, role: e.target.value })}
                  >
                    <option value="owner">owner</option>
                    <option value="admin">admin</option>
                    <option value="ba">ba</option>
                    <option value="scrum_master">scrum_master</option>
                    <option value="qa_lead">qa_lead</option>
                    <option value="tester">tester</option>
                    <option value="reviewer">reviewer</option>
                    <option value="viewer">viewer</option>
                  </Select>
                  <StatusBadge status={m.status} />
                </div>
              </div>
            ))}
          </div>
        </Card>

        <Card className="p-5 space-y-4">
          <div className="flex items-center gap-2">
            <Shield className="h-4 w-4 text-indigo-600" />
            <h2 className="text-sm font-semibold">Retention &amp; Governance</h2>
          </div>
          {retention ? (
            <div className="space-y-2 text-xs">
              <div className="flex justify-between rounded border border-border p-3">
                <span>Raw Media Retention</span>
                <strong>{retention.media_retention_days} days</strong>
              </div>
              <div className="flex justify-between rounded border border-border p-3">
                <span>Derived Artifacts Retention</span>
                <strong>{retention.derived_retention_days} days</strong>
              </div>
              <div className="flex justify-between rounded border border-border p-3">
                <span>Audit Log Retention</span>
                <strong>{retention.audit_retention_days} days</strong>
              </div>
              <label className="flex items-center justify-between rounded border border-border p-3">
                <span>Automatic Retention Purge</span>
                <input
                  type="checkbox"
                  checked={retention.auto_purge_enabled}
                  onChange={(e) => togglePurge.mutate(e.target.checked)}
                />
              </label>
            </div>
          ) : (
            <p className="text-xs text-muted">Requires Admin or Owner permissions.</p>
          )}
        </Card>
      </div>

      <Card className="p-5">
        <h2 className="text-sm font-semibold mb-3">Audit History</h2>
        <div className="space-y-2 text-xs">
          {(!audits || audits.items.length === 0) && (
            <p className="text-muted">No audit events visible (requires Admin/Owner role).</p>
          )}
          {audits?.items.map((a) => (
            <div key={a.id} className="flex flex-wrap justify-between border-b border-border pb-2">
              <span>
                <strong>{a.action}</strong> — {a.resource_type}{" "}
                {a.resource_id ? <span className="font-mono text-muted">({a.resource_id.slice(0, 8)})</span> : ""}
              </span>
              <span className="text-muted">{new Date(a.created_at).toLocaleString()}</span>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
