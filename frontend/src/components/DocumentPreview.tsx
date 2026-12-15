"use client";

import { useState } from "react";
import { API_BASE } from "@/lib/schema";

interface DocumentPreviewProps {
  fileUrl: string;
  mimeType: string;
  filename: string;
  rawText: string;
}

export default function DocumentPreview({ fileUrl, mimeType, filename, rawText }: DocumentPreviewProps) {
  const [tab, setTab] = useState<"file" | "text">("file");
  const fullUrl = `${API_BASE}${fileUrl}`;
  const downloadUrl = `${fullUrl}?download=1`;
  const isPdf = mimeType.includes("pdf") || filename.toLowerCase().endsWith(".pdf");
  const isImage = mimeType.startsWith("image/") || /\.(jpg|jpeg|png|webp|bmp)$/i.test(filename);

  return (
    <div className="flex h-full flex-col overflow-hidden rounded-lg border border-[#e2e0d8] bg-white">
      <div className="flex items-center justify-between gap-3 border-b border-[#e2e0d8] bg-[#faf9f5] px-4 py-2.5">
        <div className="truncate font-mono text-xs font-medium text-[#334155]" title={filename}>
          {filename}
        </div>
        <div className="flex shrink-0 items-center gap-1.5">
          <button
            type="button"
            onClick={() => setTab("file")}
            className={`rounded px-2.5 py-1 text-xs font-medium transition-colors ${
              tab === "file" ? "bg-[#0f172a] text-white" : "text-[#475569] hover:bg-[#eceae2]"
            }`}
          >
            Document
          </button>
          <button
            type="button"
            onClick={() => setTab("text")}
            className={`rounded px-2.5 py-1 text-xs font-medium transition-colors ${
              tab === "text" ? "bg-[#0f172a] text-white" : "text-[#475569] hover:bg-[#eceae2]"
            }`}
          >
            OCR Text
          </button>
          <a
            href={downloadUrl}
            className="rounded border border-[#d6d3c9] bg-white px-2.5 py-1 text-xs font-medium text-[#0f172a] transition-colors hover:border-[#0f172a]"
          >
            Download
          </a>
        </div>
      </div>

      <div className="min-h-[520px] flex-1 overflow-auto bg-[#f1f0ea] p-3">
        {tab === "text" ? (
          <pre className="whitespace-pre-wrap rounded border border-[#e2e0d8] bg-white p-4 font-mono text-xs leading-relaxed text-[#1e293b]">
            {rawText || "No text extracted from this file."}
          </pre>
        ) : isPdf ? (
          <iframe
            src={fullUrl}
            title={filename}
            className="h-[640px] w-full rounded border border-[#e2e0d8] bg-white"
          />
        ) : isImage ? (
          <div className="flex items-center justify-center rounded border border-[#e2e0d8] bg-white p-2">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={fullUrl} alt={filename} className="max-h-[620px] rounded object-contain" />
          </div>
        ) : (
          <div className="space-y-3 rounded border border-[#e2e0d8] bg-white p-4">
            <p className="text-xs text-[#64748b]">
              Showing extracted text for {filename}. Use Download to open the original file.
            </p>
            <pre className="whitespace-pre-wrap font-mono text-xs leading-relaxed text-[#1e293b]">
              {rawText || "No text extracted."}
            </pre>
          </div>
        )}
      </div>
    </div>
  );
}
