export default function BrandLogo() {
  return (
    <div className="group flex items-center gap-3 select-none">
      <div className="relative flex h-9 w-9 shrink-0 items-center justify-center">
        <svg
          width="36"
          height="36"
          viewBox="0 0 36 36"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
          aria-hidden="true"
          className="transition-transform duration-200 group-hover:scale-[1.03]"
        >
          {/* Back ledger sheet (offset architectural depth) */}
          <path
            d="M10 4H24.5L30 9.5V27C30 28.1046 29.1046 29 28 29H10V4Z"
            fill="#E2E0D8"
          />
          {/* Front primary folio with sharp 45-degree chamfer */}
          <path
            d="M5 7C5 5.89543 5.89543 5 7 5H20.5L27 11.5V30C27 31.1046 26.1046 32 25 32H7C5.89543 32 5 31.1046 5 30V7Z"
            fill="#0F172A"
          />
          {/* Precision folded corner */}
          <path
            d="M20.5 5L27 11.5H22C21.1716 11.5 20.5 10.8284 20.5 10V5Z"
            fill="#0D6E5C"
          />
          {/* Extracted data lines */}
          <rect x="9.5" y="13.5" width="8.5" height="1.8" rx="0.9" fill="#F7F6F2" />
          <rect x="9.5" y="17.5" width="13" height="1.8" rx="0.9" fill="#94A3B8" />
          {/* Optical verification scan beam */}
          <rect
            x="3.5"
            y="21.5"
            width="25"
            height="1.6"
            rx="0.8"
            fill="#14B8A6"
            className="transition-all duration-200 group-hover:fill-[#2DD4BF]"
          />
          <rect x="9.5" y="25.5" width="7" height="1.8" rx="0.9" fill="#64748B" />
          {/* Verification seal badge */}
          <circle cx="25.5" cy="26.5" r="5.5" fill="#0D6E5C" stroke="#FFFFFF" strokeWidth="1.5" />
          <path
            d="M23.3 26.5L24.8 28L27.9 24.9"
            stroke="#FFFFFF"
            strokeWidth="1.6"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      </div>

      <div className="flex items-center gap-2.5">
        <div className="flex flex-col leading-none">
          <span className="text-[19px] font-bold tracking-[-0.04em] text-[#0F172A]">
            Doc<span className="text-[#0D6E5C]">Ledger</span>
          </span>
          <span className="mt-1 font-mono text-[9.5px] font-medium uppercase tracking-[0.12em] text-[#64748B]">
            Verify · Review
          </span>
        </div>
      </div>
    </div>
  );
}
