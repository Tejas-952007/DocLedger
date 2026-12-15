"use client";

import { useCallback, useEffect, useState } from "react";
import DocumentPreview from "@/components/DocumentPreview";
import { API_BASE, FORM_FIELDS, SubmissionItem } from "@/lib/schema";

const STATUS_BADGE: Record<string, string> = {
  PENDING: "bg-[#fffbeb] text-[#b45309] border-[#fde68a]",
  APPROVED: "bg-[#ecfdf5] text-[#0d6e5c] border-[#a7f3d0]",
  REJECTED: "bg-[#fef2f2] text-[#b91c1c] border-[#fecaca]",
};

export default function AdminReviewPage() {
  const [allItems, setAllItems] = useState<SubmissionItem[]>([]);
  const [statusFilter, setStatusFilter] = useState<string>("ALL");
  const [formFilter, setFormFilter] = useState<string>("ALL");
  const [search, setSearch] = useState<string>("");
  const [selected, setSelected] = useState<SubmissionItem | null>(null);
  const [editData, setEditData] = useState<Record<string, string>>({});
  const [comment, setComment] = useState<string>("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const loadSubmissions = useCallback(async () => {
    const res = await fetch(`${API_BASE}/api/submissions`);
    if (res.ok) {
      const data: SubmissionItem[] = await res.json();
      setAllItems(data);
    }
  }, []);

  useEffect(() => {
    loadSubmissions();
  }, [loadSubmissions]);

  const counts = {
    ALL: allItems.length,
    PENDING: allItems.filter((i) => i.status === "PENDING").length,
    APPROVED: allItems.filter((i) => i.status === "APPROVED").length,
    REJECTED: allItems.filter((i) => i.status === "REJECTED").length,
  };

  const filteredItems = allItems.filter((item) => {
    if (statusFilter !== "ALL" && item.status !== statusFilter) return false;
    if (formFilter !== "ALL" && item.form_type !== formFilter) return false;
    if (search.trim()) {
      const q = search.trim().toLowerCase();
      return (
        item.original_filename.toLowerCase().includes(q) ||
        JSON.stringify(item.form_data).toLowerCase().includes(q)
      );
    }
    return true;
  });

  function openItem(item: SubmissionItem) {
    setSelected(item);
    setEditData({ ...item.form_data });
    setComment(item.admin_comment || "");
    setMessage(null);
  }

  async function handleSaveEdits() {
    if (!selected) return;
    setBusy(true);
    setMessage(null);
    try {
      const res = await fetch(`${API_BASE}/api/submissions/${selected.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ form_data: editData, comment: comment || "Updated by admin" }),
      });
      if (res.ok) {
        const updated: SubmissionItem = await res.json();
        setSelected(updated);
        setMessage("Changes saved and recorded in audit trail.");
        loadSubmissions();
      }
    } finally {
      setBusy(false);
    }
  }

  async function handleDecision(decision: "APPROVED" | "REJECTED", advanceNext = false) {
    if (!selected) return;
    setBusy(true);
    setMessage(null);
    try {
      const res = await fetch(`${API_BASE}/api/submissions/${selected.id}/review`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ decision, comment }),
      });
      if (res.ok) {
        const updated: SubmissionItem = await res.json();
        await loadSubmissions();
        if (advanceNext) {
          const nextPending = allItems.find((i) => i.id !== updated.id && i.status === "PENDING");
          if (nextPending) {
            openItem(nextPending);
            setMessage(`Submission #${updated.id} ${decision.toLowerCase()}. Loaded next pending #${nextPending.id}.`);
            return;
          }
        }
        setSelected(updated);
        setMessage(`Submission #${updated.id} marked ${decision.toLowerCase()}.`);
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-[#0f172a]">Admin Review Queue</h1>
          <p className="mt-0.5 text-sm text-[#475569]">
            Inspect stored documents, edit extracted fields, and approve or reject submissions.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={formFilter}
            onChange={(e) => setFormFilter(e.target.value)}
            aria-label="Filter by form type"
            className="rounded-lg border border-[#d6d3c9] bg-white px-3 py-2 text-xs font-semibold text-[#0f172a] focus:border-[#0d6e5c] focus:outline-none"
          >
            <option value="ALL">All Forms</option>
            <option value="admission">Admission</option>
            <option value="resume">Resume / CV</option>
          </select>
          <input
            type="text"
            placeholder="Search name, email, filename..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full rounded-lg border border-[#d6d3c9] bg-white px-3.5 py-2 text-sm text-[#0f172a] transition-colors focus:border-[#0d6e5c] focus:outline-none sm:w-64"
          />
          <a
            href={`${API_BASE}/api/submissions/export.csv?status=${statusFilter}&form_type=${formFilter}`}
            className="rounded-lg border border-[#d6d3c9] bg-white px-3.5 py-2 text-xs font-semibold text-[#0f172a] transition-colors hover:border-[#0f172a]"
          >
            Export CSV
          </a>
        </div>
      </div>

      {/* Clickable KPI Filter Cards */}
      <section className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {[
          { key: "ALL", label: "All Records", count: counts.ALL, accent: "border-t-[#0f172a]" },
          { key: "PENDING", label: "Pending Review", count: counts.PENDING, accent: "border-t-[#d97706]" },
          { key: "APPROVED", label: "Approved", count: counts.APPROVED, accent: "border-t-[#0d6e5c]" },
          { key: "REJECTED", label: "Rejected", count: counts.REJECTED, accent: "border-t-[#dc2626]" },
        ].map((card) => (
          <button
            key={card.key}
            type="button"
            onClick={() => setStatusFilter(card.key)}
            className={`rounded-xl border border-[#e2e0d8] border-t-[3px] ${card.accent} bg-white p-4 text-left transition-all ${statusFilter === card.key ? "ring-2 ring-[#0f172a]/15 shadow-sm" : "hover:bg-[#faf9f5]"
              }`}
          >
            <div className="text-xs font-medium text-[#64748b]">{card.label}</div>
            <div className="mt-1 font-mono text-2xl font-bold text-[#0f172a]">{card.count}</div>
          </button>
        ))}
      </section>

      {/* Submissions Table */}
      <section className="overflow-x-auto rounded-xl border border-[#e2e0d8] bg-white shadow-sm">
        <table className="min-w-full divide-y divide-[#e2e0d8] text-sm">
          <thead className="bg-[#faf9f5] text-left text-xs font-semibold text-[#475569]">
            <tr>
              <th className="px-4 py-3">Record</th>
              <th className="px-4 py-3">Applicant</th>
              <th className="px-4 py-3">Form</th>
              <th className="px-4 py-3">Stored File</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#f1f0ea]">
            {filteredItems.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-10 text-center text-sm text-[#64748b]">
                  No submissions match this filter.
                </td>
              </tr>
            ) : (
              filteredItems.map((item) => (
                <tr
                  key={item.id}
                  className={`transition-colors hover:bg-[#faf9f5] ${selected?.id === item.id ? "bg-[#f4f7f5]" : ""
                    }`}
                >
                  <td className="px-4 py-3 font-mono text-xs text-[#64748b]">#{item.id}</td>
                  <td className="px-4 py-3 font-semibold text-[#0f172a]">
                    {item.form_data.full_name || "Unnamed"}
                    <div className="text-xs font-normal text-[#64748b]">{item.form_data.email || "—"}</div>
                  </td>
                  <td className="px-4 py-3 capitalize text-[#334155]">{item.form_type}</td>
                  <td className="px-4 py-3 font-mono text-xs text-[#475569]">{item.original_filename}</td>
                  <td className="px-4 py-3">
                    <span className={`rounded border px-2 py-0.5 text-xs font-semibold ${STATUS_BADGE[item.status]}`}>
                      {item.status}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      type="button"
                      onClick={() => openItem(item)}
                      className="rounded-md border border-[#d6d3c9] bg-white px-3 py-1 text-xs font-semibold text-[#0f172a] transition-colors hover:border-[#0f172a]"
                    >
                      Inspect
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </section>

      {/* Side-by-Side Admin Review Panel */}
      {selected && (
        <section className="rounded-xl border border-[#d6d3c9] bg-white p-6 shadow-sm">
          <div className="mb-5 flex flex-wrap items-center justify-between gap-2 border-b border-[#e2e0d8] pb-3.5">
            <div>
              <h2 className="text-base font-bold text-[#0f172a]">
                Submission #{selected.id} — {selected.form_type === "admission" ? "Student Admission" : "Resume / CV"}
              </h2>
              <p className="mt-0.5 font-mono text-xs text-[#64748b]">Stored file: {selected.original_filename}</p>
            </div>
            <button
              type="button"
              onClick={() => setSelected(null)}
              className="rounded-md border border-[#d6d3c9] px-3 py-1 text-xs font-medium text-[#475569] hover:border-[#0f172a] hover:text-[#0f172a]"
            >
              Close
            </button>
          </div>

          {message && (
            <div className="mb-5 rounded-lg border border-[#a7f3d0] bg-[#ecfdf5] px-4 py-2.5 text-sm text-[#065f46]">
              {message}
            </div>
          )}

          <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-2">
            <div className="lg:sticky lg:top-20">
              <DocumentPreview
                fileUrl={selected.file_url}
                mimeType={selected.mime_type}
                filename={selected.original_filename}
                rawText={selected.raw_text || ""}
              />
            </div>

            <div className="space-y-4">
              <div className="grid grid-cols-1 gap-3.5">
                {FORM_FIELDS[selected.form_type].map((field) => (
                  <div key={field.key}>
                    <label className="mb-1 block text-xs font-semibold text-[#334155]">{field.label}</label>
                    {field.multiline ? (
                      <textarea
                        rows={2}
                        value={editData[field.key] || ""}
                        onChange={(e) => setEditData({ ...editData, [field.key]: e.target.value })}
                        className="w-full rounded-md border border-[#d6d3c9] bg-white px-3 py-1.5 text-sm text-[#0f172a] focus:border-[#0d6e5c] focus:outline-none"
                      />
                    ) : (
                      <input
                        type="text"
                        value={editData[field.key] || ""}
                        onChange={(e) => setEditData({ ...editData, [field.key]: e.target.value })}
                        className="w-full rounded-md border border-[#d6d3c9] bg-white px-3 py-1.5 text-sm text-[#0f172a] focus:border-[#0d6e5c] focus:outline-none"
                      />
                    )}
                  </div>
                ))}
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-[#334155]">Reviewer Note</label>
                <input
                  type="text"
                  placeholder="Approval note or rejection reason..."
                  value={comment}
                  onChange={(e) => setComment(e.target.value)}
                  className="w-full rounded-md border border-[#d6d3c9] bg-white px-3 py-1.5 text-sm text-[#0f172a] focus:border-[#0d6e5c] focus:outline-none"
                />
              </div>

              <div className="flex flex-wrap items-center gap-2.5 border-t border-[#e2e0d8] pt-4">
                <button
                  type="button"
                  disabled={busy}
                  onClick={handleSaveEdits}
                  className="rounded-md border border-[#d6d3c9] bg-white px-4 py-2 text-xs font-semibold text-[#0f172a] transition-colors hover:border-[#0f172a] active:translate-y-[1px] disabled:opacity-50"
                >
                  Save edits
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => handleDecision("APPROVED")}
                  className="rounded-md bg-[#0d6e5c] px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-[#0a5749] active:translate-y-[1px] disabled:opacity-50"
                >
                  Approve
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => handleDecision("APPROVED", true)}
                  className="rounded-md border border-[#0d6e5c] bg-[#ecfdf5] px-4 py-2 text-xs font-semibold text-[#0d6e5c] transition-colors hover:bg-[#d1fae5] active:translate-y-[1px] disabled:opacity-50"
                >
                  Approve &amp; Next
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => handleDecision("REJECTED")}
                  className="rounded-md bg-[#b91c1c] px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-[#991b1b] active:translate-y-[1px] disabled:opacity-50"
                >
                  Reject
                </button>
              </div>

              {/* Audit Trail */}
              <div className="border-t border-[#e2e0d8] pt-4">
                <h3 className="mb-2.5 text-xs font-semibold text-[#475569]">Audit Trail</h3>
                <div className="max-h-52 space-y-2 overflow-auto text-xs">
                  {selected.audit_logs.map((log) => (
                    <div key={log.id} className="rounded-lg border border-[#e2e0d8] bg-[#faf9f5] p-2.5">
                      <div className="flex items-center justify-between font-semibold text-[#0f172a]">
                        <span>
                          {log.actor} · {log.action}
                        </span>
                        <span className="font-mono text-[11px] font-normal text-[#64748b]">
                          {new Date(log.created_at).toLocaleString()}
                        </span>
                      </div>
                      {log.comment && <p className="mt-1 text-[#475569]">{log.comment}</p>}
                      {log.changes && (
                        <pre className="mt-1.5 whitespace-pre-wrap rounded border border-[#e2e0d8] bg-white p-2 font-mono text-[11px] text-[#334155]">
                          {JSON.stringify(log.changes, null, 2)}
                        </pre>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </section>
      )}
    </div>
  );
}
