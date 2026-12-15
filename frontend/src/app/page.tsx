"use client";

import { useState } from "react";
import Link from "next/link";
import DocumentPreview from "@/components/DocumentPreview";
import { API_BASE, ConfidenceLevel, ExtractMode, ExtractResponse, FORM_FIELDS, FieldDef, FormType } from "@/lib/schema";

const CONF_STYLES: Record<ConfidenceLevel, { label: string; badge: string; border: string }> = {
  high: {
    label: "Verified",
    badge: "bg-[#ecfdf5] text-[#0d6e5c] border-[#a7f3d0]",
    border: "border-l-[3px] border-l-[#0d6e5c]",
  },
  medium: {
    label: "Check",
    badge: "bg-[#fffbeb] text-[#b45309] border-[#fde68a]",
    border: "border-l-[3px] border-l-[#d97706]",
  },
  low: {
    label: "Missing",
    badge: "bg-[#fef2f2] text-[#b91c1c] border-[#fecaca]",
    border: "border-l-[3px] border-l-[#dc2626]",
  },
};

const ALLOWED_EXT_RE = /\.(pdf|docx|md|txt|jpg|jpeg|png|webp|bmp|tiff)$/i;

interface BatchItem {
  id: string;
  file: File;
  status: "queued" | "processing" | "ready" | "submitted" | "error";
  extracted?: ExtractResponse;
  submissionId?: number;
  error?: string;
}

function parseSkillTokens(raw: string): string[] {
  return raw
    .split(/[,|\n]/)
    .map((s) => s.replace(/^[A-Za-z\s/&]+:\s*/, "").trim())
    .filter((s) => s.length > 1 && s.length < 36)
    .slice(0, 14);
}

export default function UploadVerifyPage() {
  const [extractMode, setExtractMode] = useState<ExtractMode>("auto");
  const [autoQueueFolder, setAutoQueueFolder] = useState(true);
  const [fieldFilter, setFieldFilter] = useState<"all" | "attention">("all");
  const [dragging, setDragging] = useState(false);
  const [extracting, setExtracting] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [extracted, setExtracted] = useState<ExtractResponse | null>(null);
  const [formData, setFormData] = useState<Record<string, string>>({});
  const [submittedId, setSubmittedId] = useState<number | null>(null);
  const [lastFile, setLastFile] = useState<File | null>(null);

  // Batch / Folder queue state
  const [batchItems, setBatchItems] = useState<BatchItem[]>([]);
  const [batchRunning, setBatchRunning] = useState(false);

  async function extractSingleFile(file: File, targetType: ExtractMode): Promise<ExtractResponse> {
    const body = new FormData();
    body.append("file", file);
    body.append("form_type", targetType);

    const res = await fetch(`${API_BASE}/api/extract`, { method: "POST", body });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: "Could not read this file." }));
      throw new Error(err.detail || "Could not read this file.");
    }
    return res.json();
  }

  async function submitExtracted(data: ExtractResponse, overrides?: Record<string, string>): Promise<number> {
    const res = await fetch(`${API_BASE}/api/submissions`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        form_type: data.form_type,
        form_data: overrides || data.form_data,
        extracted_data: data.form_data,
        confidence: data.confidence,
        raw_text: data.raw_text,
        stored_filename: data.stored_filename,
        original_filename: data.original_filename,
        mime_type: data.mime_type,
        file_hash: data.file_hash,
      }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: "Could not save submission." }));
      throw new Error(err.detail || "Could not save submission.");
    }
    const saved = await res.json();
    return saved.id;
  }

  async function runExtract(file: File, targetType: ExtractMode) {
    setError(null);
    setSubmittedId(null);
    setFieldFilter("all");
    setBatchItems([]);
    setExtracting(true);
    setLastFile(file);
    try {
      const data = await extractSingleFile(file, targetType);
      setExtracted(data);
      setFormData(data.form_data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to extract document.");
    } finally {
      setExtracting(false);
    }
  }

  async function runFolderBatch(fileList: FileList | File[]) {
    const validFiles = Array.from(fileList).filter((f) => ALLOWED_EXT_RE.test(f.name));
    if (validFiles.length === 0) {
      setError("No supported files (.pdf, .docx, .md, .jpg, .png) found in selection.");
      return;
    }
    if (validFiles.length === 1) {
      await runExtract(validFiles[0], extractMode);
      return;
    }

    setError(null);
    setExtracted(null);
    setSubmittedId(null);
    setLastFile(null);

    const initial: BatchItem[] = validFiles.map((f, idx) => ({
      id: `${idx}-${f.name}`,
      file: f,
      status: "queued",
    }));
    setBatchItems(initial);
    setBatchRunning(true);

    for (let i = 0; i < initial.length; i++) {
      const itemId = initial[i].id;
      setBatchItems((prev) => prev.map((it) => (it.id === itemId ? { ...it, status: "processing" } : it)));

      try {
        const data = await extractSingleFile(initial[i].file, extractMode);
        if (autoQueueFolder) {
          const subId = await submitExtracted(data);
          setBatchItems((prev) =>
            prev.map((it) =>
              it.id === itemId ? { ...it, status: "submitted", extracted: data, submissionId: subId } : it
            )
          );
        } else {
          setBatchItems((prev) =>
            prev.map((it) => (it.id === itemId ? { ...it, status: "ready", extracted: data } : it))
          );
        }
      } catch (e) {
        const msg = e instanceof Error ? e.message : "Extraction failed";
        setBatchItems((prev) => prev.map((it) => (it.id === itemId ? { ...it, status: "error", error: msg } : it)));
      }
    }

    setBatchRunning(false);
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!extracted) return;

    const requiredMissing = FORM_FIELDS[extracted.form_type].filter(
      (f) => f.required && !String(formData[f.key] || "").trim()
    );
    if (requiredMissing.length > 0) {
      setError(`Fill required fields before saving: ${requiredMissing.map((f) => f.label).join(", ")}`);
      return;
    }

    setError(null);
    setSubmitting(true);
    try {
      const savedId = await submitExtracted(extracted, formData);
      setSubmittedId(savedId);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not save submission.");
    } finally {
      setSubmitting(false);
    }
  }

  const resolvedType: FormType = extracted?.form_type || (extractMode === "auto" ? "admission" : extractMode);
  const activeFields = FORM_FIELDS[resolvedType];

  const getFieldConf = (key: string): ConfidenceLevel => {
    const val = formData[key] || "";
    if (!val.trim()) return "low";
    return extracted?.confidence[key] === "high" ? "high" : "medium";
  };

  const verifiedCount = activeFields.filter((f) => getFieldConf(f.key) === "high").length;
  const checkCount = activeFields.filter((f) => getFieldConf(f.key) === "medium").length;
  const missingCount = activeFields.filter((f) => getFieldConf(f.key) === "low").length;
  const filledCount = verifiedCount + checkCount;
  const editedCount = extracted
    ? activeFields.filter((f) => (formData[f.key] || "") !== (extracted.form_data[f.key] || "")).length
    : 0;

  const sections = activeFields.reduce<{ title: string; fields: FieldDef[] }[]>((acc, f) => {
    const visible = fieldFilter === "all" || getFieldConf(f.key) !== "high";
    if (!visible) return acc;
    let sec = acc.find((s) => s.title === f.section);
    if (!sec) {
      sec = { title: f.section, fields: [] };
      acc.push(sec);
    }
    sec.fields.push(f);
    return acc;
  }, []);

  const looksLikeResume =
    extracted?.form_type === "admission" &&
    /\b(experience|skills|linkedin|github|summary)\b/i.test(extracted.raw_text) &&
    filledCount <= 3;

  const batchDoneCount = batchItems.filter((b) => b.status !== "queued" && b.status !== "processing").length;
  const batchSubmittedCount = batchItems.filter((b) => b.status === "submitted").length;

  return (
    <div className="space-y-6">
      {/* Upload Workspace Header */}
      <section className="rounded-lg border border-[#e2e0d8] bg-white p-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-xl font-bold tracking-tight text-[#0f172a]">Document Auto-Fill &amp; Verification</h1>
            <p className="mt-1 text-sm text-[#475569]">
              Upload a single file for split-screen verification, or select a whole folder to process one by one into the Review Queue.
            </p>
          </div>
          <div className="inline-flex shrink-0 rounded-md border border-[#d6d3c9] bg-[#f7f6f2] p-1">
            {(
              [
                { key: "auto", label: "Auto-Detect" },
                { key: "admission", label: "Admission" },
                { key: "resume", label: "Resume / CV" },
              ] as { key: ExtractMode; label: string }[]
            ).map((t) => (
              <button
                key={t.key}
                type="button"
                onClick={() => {
                  setExtractMode(t.key);
                  if (lastFile) {
                    runExtract(lastFile, t.key);
                  } else {
                    setExtracted(null);
                    setSubmittedId(null);
                  }
                }}
                className={`rounded px-3.5 py-1.5 text-xs font-semibold transition-colors ${
                  extractMode === t.key ? "bg-[#0f172a] text-white" : "text-[#475569] hover:text-[#0f172a]"
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>
        </div>

        {/* Dropzone + Folder Picker */}
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            if (e.dataTransfer.files?.length) {
              runFolderBatch(e.dataTransfer.files);
            }
          }}
          className={`mt-5 flex flex-col items-center justify-center rounded-lg border-2 border-dashed px-6 py-7 text-center transition-colors ${
            dragging ? "border-[#0d6e5c] bg-[#ecfdf5]/60" : "border-[#d6d3c9] bg-[#faf9f5]"
          }`}
        >
          <span className="text-sm font-semibold text-[#0f172a]">
            {extracting
              ? "Detecting pattern & running offline OCR..."
              : batchRunning
                ? `Processing folder one by one (${batchDoneCount} / ${batchItems.length})...`
                : "Drop files here, or choose a file or entire folder"}
          </span>

          <div className="mt-3 flex flex-wrap items-center justify-center gap-2.5">
            <label className="cursor-pointer rounded-md bg-[#0f172a] px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-[#1e293b]">
              Select File(s)
              <input
                type="file"
                multiple
                className="hidden"
                accept=".pdf,.docx,.md,.txt,.jpg,.jpeg,.png,.webp,.bmp"
                disabled={extracting || batchRunning}
                onChange={(e) => {
                  if (e.target.files?.length) runFolderBatch(e.target.files);
                }}
              />
            </label>

            <label className="cursor-pointer rounded-md border border-[#d6d3c9] bg-white px-4 py-2 text-xs font-semibold text-[#0f172a] transition-colors hover:border-[#0f172a]">
              Upload Folder (One-by-One)
              <input
                type="file"
                multiple
                // @ts-expect-error webkitdirectory is standard in Chromium/Firefox for folder upload
                webkitdirectory=""
                directory=""
                className="hidden"
                disabled={extracting || batchRunning}
                onChange={(e) => {
                  if (e.target.files?.length) runFolderBatch(e.target.files);
                }}
              />
            </label>
          </div>

          <label className="mt-3 inline-flex cursor-pointer items-center gap-2 text-xs text-[#475569]">
            <input
              type="checkbox"
              checked={autoQueueFolder}
              onChange={(e) => setAutoQueueFolder(e.target.checked)}
              className="rounded border-[#d6d3c9] text-[#0d6e5c] focus:ring-[#0d6e5c]"
            />
            Automatically send folder documents to Admin Review Queue after extraction
          </label>
        </div>

        {!extracted && batchItems.length === 0 && (
          <div className="mt-5 grid grid-cols-1 divide-y divide-[#e2e0d8] rounded-md border border-[#e2e0d8] bg-[#faf9f5] sm:grid-cols-3 sm:divide-x sm:divide-y-0">
            <div className="p-3.5">
              <div className="text-xs font-semibold text-[#0f172a]">Offline OCR &amp; Links</div>
              <p className="mt-1 text-xs leading-relaxed text-[#64748b]">
                Reads digital PDFs, clickable LinkedIn/GitHub links, Word tables, and camera photos of paper.
              </p>
            </div>
            <div className="p-3.5">
              <div className="text-xs font-semibold text-[#0f172a]">Folder One-by-One Queue</div>
              <p className="mt-1 text-xs leading-relaxed text-[#64748b]">
                Upload a whole folder; each document is extracted sequentially and queued for Admin review.
              </p>
            </div>
            <div className="p-3.5">
              <div className="text-xs font-semibold text-[#0f172a]">Admin Audit Trail</div>
              <p className="mt-1 text-xs leading-relaxed text-[#64748b]">
                Admins can edit values, approve, or reject with comments while keeping every original file stored.
              </p>
            </div>
          </div>
        )}

        {looksLikeResume && lastFile && (
          <div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-md border border-[#fde68a] bg-[#fffbeb] px-4 py-2.5 text-sm text-[#92400e]">
            <span>This document looks like a Resume / CV rather than an Admission form.</span>
            <button
              type="button"
              onClick={() => {
                setExtractMode("resume");
                runExtract(lastFile, "resume");
              }}
              className="rounded bg-[#0f172a] px-3 py-1 text-xs font-semibold text-white hover:bg-[#1e293b]"
            >
              Re-extract as Resume / CV
            </button>
          </div>
        )}

        {error && (
          <div className="mt-4 rounded-md border border-[#fecaca] bg-[#fef2f2] px-4 py-2.5 text-sm text-[#991b1b]">
            {error}
          </div>
        )}

        {submittedId && (
          <div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-md border border-[#a7f3d0] bg-[#ecfdf5] px-4 py-3 text-sm text-[#065f46]">
            <span>
              Saved to database as <strong>Submission #{submittedId}</strong> (Pending review).
            </span>
            <Link href="/admin" className="font-semibold text-[#0d6e5c] underline underline-offset-2">
              Open Review Queue
            </Link>
          </div>
        )}
      </section>

      {/* Folder Batch Progress List */}
      {batchItems.length > 0 && (
        <section className="overflow-hidden rounded-lg border border-[#e2e0d8] bg-white">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#e2e0d8] bg-[#faf9f5] px-5 py-3.5">
            <div>
              <h2 className="text-sm font-bold text-[#0f172a]">
                Folder Processing Queue ({batchDoneCount} / {batchItems.length})
              </h2>
              <p className="text-xs text-[#64748b]">
                {batchRunning
                  ? "Extracting documents one by one..."
                  : `${batchSubmittedCount} queued for Admin Review.`}
              </p>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={batchRunning}
                onClick={() => setBatchItems([])}
                className="rounded border border-[#d6d3c9] bg-white px-3 py-1.5 text-xs font-medium text-[#475569] hover:border-[#0f172a] disabled:opacity-50"
              >
                Clear List
              </button>
              <Link
                href="/admin"
                className="rounded bg-[#0d6e5c] px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-[#0a5749]"
              >
                Open Admin Review Queue
              </Link>
            </div>
          </div>

          <div className="h-1.5 w-full bg-[#e2e0d8]">
            <div
              style={{ width: `${(batchDoneCount / batchItems.length) * 100}%` }}
              className="h-full bg-[#0d6e5c] transition-all duration-300"
            />
          </div>

          <ul className="divide-y divide-[#f1f0ea]">
            {batchItems.map((item) => (
              <li key={item.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-3 text-sm">
                <div className="min-w-0 flex-1">
                  <div className="truncate font-mono text-xs font-semibold text-[#0f172a]">{item.file.name}</div>
                  {item.extracted && (
                    <div className="mt-0.5 text-xs text-[#64748b]">
                      <span className="capitalize">{item.extracted.form_type}</span>
                      {" · "}
                      {item.extracted.form_data.full_name || "Unnamed"}
                      {item.extracted.form_data.email ? ` (${item.extracted.form_data.email})` : ""}
                    </div>
                  )}
                  {item.error && <div className="mt-0.5 text-xs text-[#b91c1c]">{item.error}</div>}
                </div>

                <div className="flex items-center gap-2">
                  {item.status === "queued" && (
                    <span className="rounded border border-[#e2e0d8] bg-[#faf9f5] px-2 py-0.5 text-[11px] font-medium text-[#64748b]">
                      Queued
                    </span>
                  )}
                  {item.status === "processing" && (
                    <span className="rounded border border-[#fde68a] bg-[#fffbeb] px-2 py-0.5 text-[11px] font-semibold text-[#b45309]">
                      Extracting...
                    </span>
                  )}
                  {item.status === "submitted" && (
                    <span className="rounded border border-[#a7f3d0] bg-[#ecfdf5] px-2 py-0.5 text-[11px] font-semibold text-[#0d6e5c]">
                      Queued #{item.submissionId}
                    </span>
                  )}
                  {item.status === "ready" && (
                    <span className="rounded border border-[#a7f3d0] bg-[#ecfdf5] px-2 py-0.5 text-[11px] font-semibold text-[#0d6e5c]">
                      Extracted
                    </span>
                  )}
                  {item.status === "error" && (
                    <span className="rounded border border-[#fecaca] bg-[#fef2f2] px-2 py-0.5 text-[11px] font-semibold text-[#b91c1c]">
                      Failed
                    </span>
                  )}
                  {item.extracted && (
                    <button
                      type="button"
                      onClick={() => {
                        setExtracted(item.extracted!);
                        setFormData(item.extracted!.form_data);
                        setSubmittedId(item.submissionId || null);
                      }}
                      className="rounded border border-[#d6d3c9] bg-white px-2.5 py-1 text-xs font-semibold text-[#0f172a] hover:border-[#0f172a]"
                    >
                      Inspect
                    </button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}

      {/* Split-Screen Verification */}
      {extracted && (
        <section className="grid grid-cols-1 items-start gap-6 lg:grid-cols-2">
          <div className="lg:sticky lg:top-20">
            <DocumentPreview
              fileUrl={extracted.file_url}
              mimeType={extracted.mime_type}
              filename={extracted.original_filename}
              rawText={extracted.raw_text}
            />
          </div>

          <form onSubmit={handleSubmit} className="overflow-hidden rounded-lg border border-[#e2e0d8] bg-white">
            <div className="border-b border-[#e2e0d8] bg-[#faf9f5] px-5 py-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2">
                    <h2 className="text-base font-bold text-[#0f172a]">
                      {extracted.form_type === "resume" ? "Resume / CV" : "Student Admission"}
                    </h2>
                    <span className="rounded border border-[#e2e0d8] bg-white px-2 py-0.5 font-mono text-[11px] text-[#475569]">
                      {extracted.extraction_method}
                    </span>
                  </div>
                  <p className="mt-0.5 text-xs text-[#64748b]">
                    {filledCount} of {activeFields.length} fields populated
                    {editedCount > 0 ? ` · ${editedCount} edited` : ""}
                  </p>
                </div>

                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => {
                      setExtracted(null);
                      setFormData({});
                      setLastFile(null);
                      setSubmittedId(null);
                      setError(null);
                    }}
                    className="rounded border border-[#d6d3c9] bg-white px-2.5 py-1 text-[11px] font-medium text-[#475569] hover:border-[#0f172a] hover:text-[#0f172a]"
                  >
                    Clear
                  </button>
                  {extracted.duplicate_submission_id && (
                    <span className="rounded border border-[#fde68a] bg-[#fffbeb] px-2 py-1 text-[11px] font-medium text-[#b45309]">
                      Duplicate #{extracted.duplicate_submission_id}
                    </span>
                  )}
                  <div className="inline-flex rounded border border-[#d6d3c9] bg-white p-0.5 text-[11px] font-medium">
                    <button
                      type="button"
                      onClick={() => setFieldFilter("all")}
                      className={`rounded px-2 py-1 ${
                        fieldFilter === "all" ? "bg-[#0f172a] text-white" : "text-[#475569]"
                      }`}
                    >
                      All ({activeFields.length})
                    </button>
                    <button
                      type="button"
                      onClick={() => setFieldFilter("attention")}
                      className={`rounded px-2 py-1 ${
                        fieldFilter === "attention" ? "bg-[#0f172a] text-white" : "text-[#475569]"
                      }`}
                    >
                      Needs check ({checkCount + missingCount})
                    </button>
                  </div>
                </div>
              </div>

              <div className="mt-3 flex h-1.5 w-full overflow-hidden rounded-full bg-[#e2e0d8]">
                <div
                  style={{ width: `${(verifiedCount / activeFields.length) * 100}%` }}
                  className="bg-[#0d6e5c] transition-all"
                />
                <div
                  style={{ width: `${(checkCount / activeFields.length) * 100}%` }}
                  className="bg-[#d97706] transition-all"
                />
                <div
                  style={{ width: `${(missingCount / activeFields.length) * 100}%` }}
                  className="bg-[#dc2626] transition-all"
                />
              </div>
              <div className="mt-2 flex flex-wrap items-center gap-4 text-[11px] text-[#475569]">
                <span className="flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-full bg-[#0d6e5c]" /> Verified ({verifiedCount})
                </span>
                <span className="flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-full bg-[#d97706]" /> Check ({checkCount})
                </span>
                <span className="flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-full bg-[#dc2626]" /> Missing ({missingCount})
                </span>
              </div>
            </div>

            <div className="divide-y divide-[#e2e0d8] px-5">
              {sections.length === 0 ? (
                <div className="py-10 text-center text-sm text-[#64748b]">
                  Every field is verified. Switch to &quot;All&quot; to inspect or edit values.
                </div>
              ) : (
                sections.map((section) => (
                  <div key={section.title} className="py-5">
                    <h3 className="mb-3.5 text-xs font-bold uppercase tracking-wide text-[#475569]">
                      {section.title}
                    </h3>
                    <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2">
                      {section.fields.map((field) => {
                        const val = formData[field.key] || "";
                        const origVal = extracted.form_data[field.key] || "";
                        const isModified = val !== origVal;
                        const conf = getFieldConf(field.key);
                        const style = CONF_STYLES[conf];
                        const skillTokens = field.key === "skills" && val ? parseSkillTokens(val) : [];

                        return (
                          <div key={field.key} className={field.fullWidth ? "sm:col-span-2" : ""}>
                            <div className="mb-1 flex items-center justify-between gap-2">
                              <label className="text-xs font-semibold text-[#1e293b]">
                                {field.label}
                                {field.required && <span className="ml-0.5 text-[#b91c1c]">*</span>}
                              </label>
                              <div className="flex items-center gap-1.5">
                                {isModified && (
                                  <button
                                    type="button"
                                    onClick={() => setFormData({ ...formData, [field.key]: origVal })}
                                    className="font-mono text-[10px] text-[#64748b] underline hover:text-[#0f172a]"
                                  >
                                    Reset
                                  </button>
                                )}
                                <span className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold ${style.badge}`}>
                                  {style.label}
                                </span>
                              </div>
                            </div>
                            {field.multiline ? (
                              <textarea
                                rows={field.key === "experience" || field.key === "education" ? 4 : 3}
                                placeholder={field.placeholder || ""}
                                value={val}
                                onChange={(e) => setFormData({ ...formData, [field.key]: e.target.value })}
                                className={`w-full rounded-md border border-[#d6d3c9] bg-white px-3 py-2 text-sm leading-relaxed text-[#0f172a] transition-colors focus:border-[#0d6e5c] focus:outline-none ${style.border}`}
                              />
                            ) : (
                              <input
                                type="text"
                                placeholder={field.placeholder || ""}
                                value={val}
                                onChange={(e) => setFormData({ ...formData, [field.key]: e.target.value })}
                                className={`w-full rounded-md border border-[#d6d3c9] bg-white px-3 py-2 text-sm text-[#0f172a] transition-colors focus:border-[#0d6e5c] focus:outline-none ${style.border}`}
                              />
                            )}
                            {skillTokens.length > 0 && (
                              <div className="mt-1.5 flex flex-wrap gap-1">
                                {skillTokens.map((tok) => (
                                  <span
                                    key={tok}
                                    className="rounded border border-[#e2e0d8] bg-[#faf9f5] px-2 py-0.5 text-[11px] font-medium text-[#334155]"
                                  >
                                    {tok}
                                  </span>
                                ))}
                              </div>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  </div>
                ))
              )}
            </div>

            <div className="flex items-center justify-between border-t border-[#e2e0d8] bg-[#faf9f5] px-5 py-4">
              <span className="text-xs text-[#64748b]">
                {missingCount > 0 ? `${missingCount} fields empty — verify before saving` : "Ready to save"}
              </span>
              <button
                type="submit"
                disabled={submitting}
                className="rounded-md bg-[#0d6e5c] px-5 py-2 text-sm font-semibold text-white transition-all hover:bg-[#0a5749] active:translate-y-[1px] disabled:opacity-50"
              >
                {submitting ? "Saving..." : "Save to review queue"}
              </button>
            </div>
          </form>
        </section>
      )}
    </div>
  );
}
