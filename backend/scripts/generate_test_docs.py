"""Generate 10 realistic test documents: 5 PDFs (4 digital + 1 scanned) and 5 camera-photo paper images."""

from pathlib import Path
import cv2
import fitz
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

OUT_DIR = Path(__file__).resolve().parent.parent.parent / "test_documents"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def _find_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ]
        if bold
        else [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        ]
    )
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def _create_pdf_kv(filename: str, title: str, lines: list[str]) -> Path:
    path = OUT_DIR / filename
    doc = SimpleDocTemplate(str(path), pagesize=A4)
    styles = getSampleStyleSheet()
    story = [Paragraph(f"<b>{title}</b>", styles["Title"]), Spacer(1, 14)]
    for ln in lines:
        story.append(Paragraph(ln, styles["Normal"]))
        story.append(Spacer(1, 6))
    doc.build(story)
    return path


def _create_pdf_table(filename: str, title: str, rows: list[list[str]]) -> Path:
    path = OUT_DIR / filename
    doc = SimpleDocTemplate(str(path), pagesize=A4)
    styles = getSampleStyleSheet()
    story = [Paragraph(f"<b>{title}</b>", styles["Title"]), Spacer(1, 16)]
    tbl = Table(rows, colWidths=[170, 310])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f2937")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("PADDING", (0, 0), (-1, -1), 7),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ]
        )
    )
    story.append(tbl)
    doc.build(story)
    return path


def _render_paper_image(
    title: str,
    lines: list[str],
    tilt_deg: float = 0.0,
    shadow_mode: str = "none",
    low_light: bool = False,
) -> np.ndarray:
    """Render a crisp paper document, then apply realistic camera-photo artifacts."""
    w, h = 1240, 1754
    paper = Image.new("RGB", (w, h), (246, 243, 236))  # warm off-white paper
    draw = ImageDraw.Draw(paper)

    font_title = _find_font(38, bold=True)
    font_body = _find_font(26, bold=False)

    # Subtle paper border
    draw.rectangle([50, 50, w - 50, h - 50], outline=(190, 185, 175), width=2)
    draw.text((90, 95), title, fill=(25, 25, 28), font=font_title)
    draw.line([(90, 150), (w - 90, 150)], fill=(60, 60, 65), width=2)

    y = 190
    for ln in lines:
        draw.text((90, y), ln, fill=(30, 30, 34), font=font_body)
        y += 52

    img = cv2.cvtColor(np.array(paper), cv2.COLOR_RGB2BGR)

    # Desk background + slight tilt (camera angle)
    if abs(tilt_deg) > 0.1:
        desk = np.full((h + 120, w + 120, 3), (122, 102, 84), dtype=np.uint8)
        desk[60 : 60 + h, 60 : 60 + w] = img
        center = (desk.shape[1] // 2, desk.shape[0] // 2)
        mat = cv2.getRotationMatrix2D(center, tilt_deg, 0.96)
        img = cv2.warpAffine(desk, mat, (desk.shape[1], desk.shape[0]), borderValue=(110, 92, 75))

    # Uneven shadow / lighting gradient
    if shadow_mode in {"diagonal", "crease"}:
        yy, xx = np.mgrid[0 : img.shape[0], 0 : img.shape[1]]
        if shadow_mode == "diagonal":
            grad = 0.58 + 0.42 * ((xx / img.shape[1] + yy / img.shape[0]) / 2.0)
        else:
            # Paper fold / crease band across middle
            dist = np.abs(yy - img.shape[0] * 0.48) / 140.0
            grad = np.clip(0.68 + 0.32 * np.tanh(dist), 0.68, 1.0)
        img = np.clip(img.astype(np.float32) * grad[..., None], 0, 255).astype(np.uint8)

    if low_light:
        img = np.clip(img.astype(np.float32) * 0.72 + 12, 0, 255).astype(np.uint8)

    # Subtle camera sensor noise + slight lens softness
    rng = np.random.default_rng(42)
    noise = rng.normal(0, 4.5, img.shape).astype(np.float32)
    img = np.clip(img.astype(np.float32) + noise, 0, 255).astype(np.uint8)
    pil_out = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB)).filter(ImageFilter.GaussianBlur(radius=0.35))
    return cv2.cvtColor(np.array(pil_out), cv2.COLOR_RGB2BGR)


def generate_all():
    # --- 5 PDFs ---
    _create_pdf_kv(
        "01_admission_digital.pdf",
        "STUDENT ADMISSION APPLICATION FORM",
        [
            "Full Name: Aarav Rajesh Kulkarni",
            "Date of Birth: 14/07/2006",
            "Gender: Male",
            "Email: aarav.kulkarni@example.com",
            "Phone: +91 98230 11223",
            "Guardian Name: Rajesh Kulkarni",
            "Address: 42 Shivajinagar, Pune, Maharashtra 411005",
            "10th Percentage: 92.4%",
            "12th Percentage: 88.6%",
            "Course: B.Tech Computer Science",
            "Category: General",
        ],
    )

    _create_pdf_table(
        "02_admission_table.pdf",
        "COLLEGE ADMISSION RECORD (TABULAR)",
        [
            ["Field", "Applicant Detail"],
            ["Student Name", "Priya Suresh Deshmukh"],
            ["DOB", "22-03-2007"],
            ["Gender", "Female"],
            ["Email ID", "priya.deshmukh@example.edu"],
            ["Mobile No", "9765432109"],
            ["Father Name", "Suresh Deshmukh"],
            ["Permanent Address", "19 Tilak Road, Nashik, Maharashtra 422001"],
            ["SSC Percentage", "94.20%"],
            ["HSC Percentage", "90.50%"],
            ["Course Applied", "B.E. Information Technology"],
            ["Category", "OBC"],
        ],
    )

    _create_pdf_kv(
        "03_resume_digital.pdf",
        "CURRICULUM VITAE",
        [
            "Full Name: Rohan Vikram Patil",
            "Email: rohan.patil.dev@example.com",
            "Phone: +91 98901 44556",
            "Location: Pune, Maharashtra",
            "LinkedIn: https://linkedin.com/in/rohan-patil-dev",
            "GitHub: https://github.com/rohanpatil-dev",
            "Summary: Full-stack software engineer with 3 years of experience building Python and React applications.",
            "Skills: Python, FastAPI, TypeScript, React, Next.js, PostgreSQL, Docker",
            "Education: B.E. Computer Engineering, SPPU Pune (2022) - 8.7 CGPA",
            "Experience: Software Engineer at CloudScale Tech (2022-2025) - Built REST APIs and document pipelines.",
        ],
    )

    _create_pdf_kv(
        "04_resume_modern.pdf",
        "Sneha Anil Joshi",
        [
            "Data Analyst | Pune, India",
            "Email: sneha.joshi.data@example.com | Mobile: 9811223344",
            "LinkedIn: linkedin.com/in/snehajoshi-data",
            "GitHub: github.com/snehajoshi",
            "Objective:",
            "Analytical data specialist seeking roles in BI dashboards and SQL pipeline engineering.",
            "Technical Skills:",
            "Python, Pandas, SQL, Power BI, Excel, PostgreSQL",
            "Education:",
            "B.Sc. Statistics, Fergusson College, Pune (2023)",
            "Work Experience:",
            "Junior Data Analyst at FinMetrics (2023-2025) - Automated weekly KPI reports.",
        ],
    )

    # 05: Scanned image-only PDF (zero digital text)
    scanned_img = _render_paper_image(
        "ADMISSION FORM - SCANNED COPY",
        [
            "Full Name: Omkar Mahesh Shinde",
            "Date of Birth: 09/11/2006",
            "Gender: Male",
            "Email: omkar.shinde06@example.com",
            "Phone: 9850012345",
            "Guardian Name: Mahesh Shinde",
            "Address: 12 Kothrud, Pune 411038",
            "10th Percentage: 86.8%",
            "12th Percentage: 84.2%",
            "Course: B.Tech Mechanical Engineering",
            "Category: General",
        ],
        tilt_deg=1.5,
        shadow_mode="diagonal",
    )
    scanned_png = OUT_DIR / "_tmp_scanned.png"
    cv2.imwrite(str(scanned_png), scanned_img)
    pdf_doc = fitz.open()
    page = pdf_doc.new_page(width=595, height=842)
    page.insert_image(fitz.Rect(0, 0, 595, 842), filename=str(scanned_png))
    pdf_doc.save(str(OUT_DIR / "05_admission_scanned.pdf"))
    pdf_doc.close()
    scanned_png.unlink(missing_ok=True)

    # --- 5 Camera-Style Paper Images ("kagad camera photo wala") ---
    cam_specs = [
        (
            "06_admission_camera_tilt.jpg",
            "STUDENT ADMISSION FORM",
            [
                "Full Name: Ananya Prakash Sawant",
                "Date of Birth: 18/05/2006",
                "Gender: Female",
                "Email: ananya.sawant@example.com",
                "Phone: +91 97620 55443",
                "Guardian Name: Prakash Sawant",
                "Address: 78 Dadar West, Mumbai 400028",
                "10th Percentage: 91.0%",
                "12th Percentage: 89.4%",
                "Course: B.Tech Electronics",
                "Category: General",
            ],
            {"tilt_deg": 2.4, "shadow_mode": "none", "low_light": False},
        ),
        (
            "07_admission_camera_shadow.jpg",
            "ADMISSION APPLICATION",
            [
                "Student Name: Siddharth Nitin Kale",
                "DOB: 04-12-2006",
                "Gender: Male",
                "Email: siddharth.kale@example.com",
                "Mobile: 9922334455",
                "Father Name: Nitin Kale",
                "Address: 55 Sadashiv Peth, Pune 411030",
                "10th Marks: 85.6%",
                "12th Marks: 82.0%",
                "Course: BCA Computer Applications",
                "Category: OBC",
            ],
            {"tilt_deg": -1.8, "shadow_mode": "diagonal", "low_light": False},
        ),
        (
            "08_resume_camera_desk.jpg",
            "RESUME",
            [
                "Full Name: Neha Santosh Gokhale",
                "Email: neha.gokhale@example.com",
                "Phone: 9834567890",
                "Location: Bengaluru, Karnataka",
                "LinkedIn: linkedin.com/in/nehagokhale",
                "GitHub: github.com/nehagokhale",
                "Skills: Java, Spring Boot, React, MySQL, AWS",
                "Education: B.E. Information Science, VTU (2023)",
                "Experience: Backend Intern at FinTech Labs (6 months)",
                "Summary: Java backend developer focused on scalable microservices.",
            ],
            {"tilt_deg": 2.0, "shadow_mode": "none", "low_light": False},
        ),
        (
            "09_resume_camera_lowlight.jpg",
            "CANDIDATE RESUME",
            [
                "Full Name: Vivek Ramesh Bhosale",
                "Email: vivek.bhosale@example.com",
                "Phone: +91 98221 99887",
                "Location: Nagpur, Maharashtra",
                "LinkedIn: linkedin.com/in/vivekbhosale",
                "GitHub: github.com/vivek-bhosale",
                "Skills: Python, Django, HTML, CSS, PostgreSQL",
                "Education: MCA, Nagpur University (2024)",
                "Experience: Junior Web Developer at WebCraft (2024-2025)",
                "Summary: Web developer experienced in Django and PostgreSQL.",
            ],
            {"tilt_deg": -1.5, "shadow_mode": "diagonal", "low_light": True},
        ),
        (
            "10_admission_camera_crumpled.jpg",
            "STUDENT ADMISSION SHEET",
            [
                "Full Name: Tanvi Deepak Pawar",
                "Date of Birth: 29/01/2007",
                "Gender: Female",
                "Email: tanvi.pawar07@example.com",
                "Phone: 9870112233",
                "Guardian Name: Deepak Pawar",
                "Address: 34 Baner Road, Pune 411045",
                "10th Percentage: 93.2%",
                "12th Percentage: 91.8%",
                "Course: B.Tech Artificial Intelligence",
                "Category: EWS",
            ],
            {"tilt_deg": 1.7, "shadow_mode": "crease", "low_light": False},
        ),
    ]

    for fname, title, lines, kwargs in cam_specs:
        img = _render_paper_image(title, lines, **kwargs)
        cv2.imwrite(str(OUT_DIR / fname), img, [cv2.IMWRITE_JPEG_QUALITY, 90])

    print(f"Generated 10 test documents in {OUT_DIR}")


if __name__ == "__main__":
    generate_all()
