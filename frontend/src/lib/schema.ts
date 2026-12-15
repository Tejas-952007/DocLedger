export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";

export type FormType = "admission" | "resume";
export type ExtractMode = "auto" | FormType;
export type ConfidenceLevel = "high" | "medium" | "low";

export interface FieldDef {
  key: string;
  label: string;
  section: string;
  multiline?: boolean;
  fullWidth?: boolean;
  required?: boolean;
  placeholder?: string;
}

export const FORM_FIELDS: Record<FormType, FieldDef[]> = {
  admission: [
    { key: "full_name", label: "Full Name", section: "Applicant Details", required: true },
    { key: "dob", label: "Date of Birth", section: "Applicant Details", required: true, placeholder: "DD/MM/YYYY" },
    { key: "gender", label: "Gender", section: "Applicant Details" },
    { key: "category", label: "Category", section: "Applicant Details" },
    { key: "email", label: "Email Address", section: "Applicant Details", required: true },
    { key: "phone", label: "Phone Number", section: "Applicant Details", required: true },
    { key: "guardian_name", label: "Guardian / Father Name", section: "Applicant Details" },
    { key: "course", label: "Course Applied", section: "Academic & Course", required: true },
    { key: "tenth_percentage", label: "10th / SSC Percentage", section: "Academic & Course" },
    { key: "twelfth_percentage", label: "12th / HSC Percentage", section: "Academic & Course" },
    { key: "address", label: "Permanent Address", section: "Applicant Details", multiline: true, fullWidth: true },
  ],
  resume: [
    { key: "full_name", label: "Full Name", section: "Contact & Links", required: true },
    { key: "email", label: "Email Address", section: "Contact & Links", required: true },
    { key: "phone", label: "Phone Number", section: "Contact & Links", required: true, placeholder: "+91 98XXXXXXXX" },
    { key: "location", label: "Location", section: "Contact & Links" },
    { key: "linkedin", label: "LinkedIn", section: "Contact & Links", placeholder: "linkedin.com/in/..." },
    { key: "github", label: "GitHub", section: "Contact & Links", placeholder: "github.com/..." },
    { key: "summary", label: "Professional Summary", section: "Profile & Skills", multiline: true, fullWidth: true },
    { key: "skills", label: "Technical Skills", section: "Profile & Skills", multiline: true, fullWidth: true },
    { key: "experience", label: "Experience", section: "Experience & Education", multiline: true, fullWidth: true },
    { key: "education", label: "Education", section: "Experience & Education", multiline: true, fullWidth: true },
    { key: "projects", label: "Projects", section: "Experience & Education", multiline: true, fullWidth: true },
    { key: "certifications", label: "Certifications & Awards", section: "Experience & Education", multiline: true, fullWidth: true },
  ],
};

export interface ExtractResponse {
  form_type: FormType;
  stored_filename: string;
  original_filename: string;
  mime_type: string;
  file_hash: string;
  file_url: string;
  form_data: Record<string, string>;
  confidence: Record<string, ConfidenceLevel>;
  raw_text: string;
  extraction_method: string;
  duplicate_submission_id: number | null;
}

export interface AuditLogItem {
  id: number;
  actor: string;
  action: string;
  changes: Record<string, { old: string; new: string }> | null;
  comment: string | null;
  created_at: string;
}

export interface SubmissionItem {
  id: number;
  form_type: FormType;
  status: "PENDING" | "APPROVED" | "REJECTED";
  form_data: Record<string, string>;
  extracted_data: Record<string, string>;
  confidence: Record<string, ConfidenceLevel>;
  raw_text: string;
  stored_filename: string;
  original_filename: string;
  mime_type: string;
  file_url: string;
  admin_comment: string | null;
  created_at: string;
  updated_at: string;
  audit_logs: AuditLogItem[];
}
