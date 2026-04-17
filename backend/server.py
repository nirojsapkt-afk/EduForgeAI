from dotenv import load_dotenv
from pathlib import Path

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

from fastapi import FastAPI, APIRouter, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from bson import ObjectId
import os
import logging
import bcrypt
import jwt
import secrets
import json
import io
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime, timezone, timedelta
from groq import Groq
from fpdf import FPDF
from docx import Document
from docx.shared import Pt, Inches, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from pptx import Presentation
from pptx.util import Inches as PptxInches, Pt as PptxPt, Emu
from pptx.dml.color import RGBColor as PptxRGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
import re
import unicodedata

def sanitize_filename(filename: str) -> str:
    """Sanitize filename for HTTP Content-Disposition header (ASCII only)."""
    # Normalize unicode characters
    normalized = unicodedata.normalize('NFKD', filename)
    # Remove non-ASCII characters
    ascii_only = normalized.encode('ascii', 'ignore').decode('ascii')
    # Replace spaces and special chars with underscores
    safe = re.sub(r'[^\w\-.]', '_', ascii_only)
    # Remove multiple underscores
    safe = re.sub(r'_+', '_', safe)
    # Remove leading/trailing underscores
    safe = safe.strip('_')
    return safe or 'export'

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# MongoDB
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Groq
groq_client = Groq(api_key=os.environ.get('GROQ_API_KEY'))

# JWT
JWT_ALGORITHM = "HS256"

def get_jwt_secret():
    return os.environ["JWT_SECRET"]

def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))

def create_access_token(user_id: str, email: str) -> str:
    payload = {"sub": user_id, "email": email, "exp": datetime.now(timezone.utc) + timedelta(minutes=60), "type": "access"}
    return jwt.encode(payload, get_jwt_secret(), algorithm=JWT_ALGORITHM)

def create_refresh_token(user_id: str) -> str:
    payload = {"sub": user_id, "exp": datetime.now(timezone.utc) + timedelta(days=7), "type": "refresh"}
    return jwt.encode(payload, get_jwt_secret(), algorithm=JWT_ALGORITHM)

async def get_current_user(request: Request):
    token = request.cookies.get("access_token")
    if not token:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        payload = jwt.decode(token, get_jwt_secret(), algorithms=[JWT_ALGORITHM])
        if payload.get("type") != "access":
            raise HTTPException(status_code=401, detail="Invalid token type")
        user = await db.users.find_one({"_id": ObjectId(payload["sub"])})
        if not user:
            raise HTTPException(status_code=401, detail="User not found")
        user["_id"] = str(user["_id"])
        user.pop("password_hash", None)
        return user
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

async def get_optional_user(request: Request):
    try:
        return await get_current_user(request)
    except HTTPException:
        return None

# App
app = FastAPI()
api_router = APIRouter(prefix="/api")

# --- Pydantic Models ---
class RegisterRequest(BaseModel):
    email: str
    password: str
    name: str

class LoginRequest(BaseModel):
    email: str
    password: str

class GenerateRequest(BaseModel):
    subject: str
    grade_level: str
    topic: str
    difficulty: str = "medium"
    num_questions: int = 10
    gen_type: str = "worksheet"

class ExportRequest(BaseModel):
    content: str
    title: str
    format: str = "pdf"

# --- Auth Routes ---
@api_router.post("/auth/register")
async def register(req: RegisterRequest, response: Response):
    email = req.email.lower().strip()
    existing = await db.users.find_one({"email": email})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    hashed = hash_password(req.password)
    user_doc = {
        "email": email,
        "password_hash": hashed,
        "name": req.name,
        "role": "user",
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    result = await db.users.insert_one(user_doc)
    user_id = str(result.inserted_id)
    access_token = create_access_token(user_id, email)
    refresh_token = create_refresh_token(user_id)
    response.set_cookie(key="access_token", value=access_token, httponly=True, secure=False, samesite="lax", max_age=3600, path="/")
    response.set_cookie(key="refresh_token", value=refresh_token, httponly=True, secure=False, samesite="lax", max_age=604800, path="/")
    return {"id": user_id, "email": email, "name": req.name, "role": "user"}

@api_router.post("/auth/login")
async def login(req: LoginRequest, request: Request, response: Response):
    email = req.email.lower().strip()
    ip = request.client.host if request.client else "unknown"
    identifier = f"{ip}:{email}"
    attempt = await db.login_attempts.find_one({"identifier": identifier})
    if attempt and attempt.get("count", 0) >= 5:
        locked_until = attempt.get("locked_until")
        if locked_until and datetime.now(timezone.utc) < datetime.fromisoformat(locked_until):
            raise HTTPException(status_code=429, detail="Too many failed attempts. Try again in 15 minutes.")
        else:
            await db.login_attempts.delete_one({"identifier": identifier})
    user = await db.users.find_one({"email": email})
    if not user or not verify_password(req.password, user["password_hash"]):
        await db.login_attempts.update_one(
            {"identifier": identifier},
            {"$inc": {"count": 1}, "$set": {"locked_until": (datetime.now(timezone.utc) + timedelta(minutes=15)).isoformat()}},
            upsert=True
        )
        raise HTTPException(status_code=401, detail="Invalid email or password")
    await db.login_attempts.delete_one({"identifier": identifier})
    user_id = str(user["_id"])
    access_token = create_access_token(user_id, email)
    refresh_token = create_refresh_token(user_id)
    response.set_cookie(key="access_token", value=access_token, httponly=True, secure=False, samesite="lax", max_age=3600, path="/")
    response.set_cookie(key="refresh_token", value=refresh_token, httponly=True, secure=False, samesite="lax", max_age=604800, path="/")
    return {"id": user_id, "email": user["email"], "name": user.get("name", ""), "role": user.get("role", "user")}

@api_router.post("/auth/logout")
async def logout(response: Response):
    response.delete_cookie("access_token", path="/")
    response.delete_cookie("refresh_token", path="/")
    return {"message": "Logged out"}

@api_router.get("/auth/me")
async def get_me(request: Request):
    user = await get_current_user(request)
    return user

@api_router.post("/auth/refresh")
async def refresh_token(request: Request, response: Response):
    token = request.cookies.get("refresh_token")
    if not token:
        raise HTTPException(status_code=401, detail="No refresh token")
    try:
        payload = jwt.decode(token, get_jwt_secret(), algorithms=[JWT_ALGORITHM])
        if payload.get("type") != "refresh":
            raise HTTPException(status_code=401, detail="Invalid token type")
        user = await db.users.find_one({"_id": ObjectId(payload["sub"])})
        if not user:
            raise HTTPException(status_code=401, detail="User not found")
        user_id = str(user["_id"])
        new_access = create_access_token(user_id, user["email"])
        response.set_cookie(key="access_token", value=new_access, httponly=True, secure=False, samesite="lax", max_age=3600, path="/")
        return {"message": "Token refreshed"}
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Refresh token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid refresh token")

# --- Guest Tracking ---
@api_router.get("/guest/remaining")
async def guest_remaining(request: Request):
    fingerprint = request.query_params.get("fp", request.client.host if request.client else "unknown")
    guest = await db.guest_usage.find_one({"fingerprint": fingerprint})
    used = guest["count"] if guest else 0
    return {"remaining": max(0, 3 - used), "used": used}

async def check_guest_limit(request: Request):
    fingerprint = request.query_params.get("fp", request.client.host if request.client else "unknown")
    guest = await db.guest_usage.find_one({"fingerprint": fingerprint})
    used = guest["count"] if guest else 0
    if used >= 3:
        raise HTTPException(status_code=403, detail="Guest limit reached. Please sign in for unlimited access.")
    await db.guest_usage.update_one(
        {"fingerprint": fingerprint},
        {"$inc": {"count": 1}, "$set": {"last_used": datetime.now(timezone.utc).isoformat()}},
        upsert=True
    )

# --- AI Generation ---
MATH_NOTATION_INSTRUCTIONS = """
CRITICAL MATH FORMATTING RULES - Follow these EXACTLY:
- For exponents/powers: Use Unicode superscript characters. Examples: x² (not x^2), y³ (not y^3), a⁴, n⁵, 10⁶, x⁻¹, x⁰
  Superscript digits: ⁰ ¹ ² ³ ⁴ ⁵ ⁶ ⁷ ⁸ ⁹ ⁺ ⁻ ⁿ
- For subscripts: Use Unicode subscript characters. Examples: x₁ (not x_1), H₂O, a₀, CO₂
  Subscript digits: ₀ ₁ ₂ ₃ ₄ ₅ ₆ ₇ ₈ ₉
- For common fractions: Use Unicode fraction characters: ½ ⅓ ⅔ ¼ ¾ ⅕ ⅖ ⅗ ⅘ ⅙ ⅚ ⅛ ⅜ ⅝ ⅞
- For other fractions: Write as numerator⁄denominator using the fraction slash ⁄ (U+2044). Example: 5⁄7, 11⁄12
- For square roots: Use √ radical sign directly. Examples: √2, √(x+1), √16 = 4
- For cube roots: Use ∛. Example: ∛8 = 2
- For fourth roots: Use ∜. Example: ∜16 = 2
- Use proper math symbols: × (multiplication), ÷ (division), ± (plus-minus), ≠ (not equal), ≤ (less or equal), ≥ (greater or equal), ∞ (infinity), π (pi), θ (theta), Δ (delta), Σ (sum), ∫ (integral), ∂ (partial), ∈ (element of), ∉ (not element of), ⊂ (subset), ∪ (union), ∩ (intersection), ° (degree)
- NEVER use ^, _, sqrt(), or plain text for these. Always use the Unicode symbols.
"""

def build_worksheet_prompt(subject, grade_level, topic, difficulty, num_questions):
    return f"""You are an expert educator. Create a professional worksheet for classroom use.

Subject: {subject}
Grade Level: {grade_level}
Topic: {topic}
Difficulty: {difficulty}
Number of Questions: {num_questions}

Requirements:
- Mix of multiple choice (60%) and short answer (40%) questions
- Number each question clearly
- For multiple choice, use A, B, C, D options
- Include clear instructions at the top
- Make questions progressively harder
- Include an answer key at the end
{MATH_NOTATION_INSTRUCTIONS}
Format the output as clean, structured text ready for printing. Use clear section headers."""

def build_quiz_prompt(subject, grade_level, topic, difficulty, num_questions):
    return f"""You are an expert educator. Create a quiz for classroom assessment.

Subject: {subject}
Grade Level: {grade_level}
Topic: {topic}
Difficulty: {difficulty}
Number of Questions: {num_questions}

Requirements:
- Mix of multiple choice and short answer questions
- Number each question clearly with point values
- For multiple choice, use A, B, C, D options
- Include a complete answer key at the end
- Include total points and grading scale
- Make it suitable for a timed assessment
{MATH_NOTATION_INSTRUCTIONS}
Format the output as clean, structured text ready for printing."""

def build_lesson_prompt(subject, grade_level, topic, difficulty, num_questions):
    return f"""You are an expert educator. Create a comprehensive lesson summary.

Subject: {subject}
Grade Level: {grade_level}
Topic: {topic}
Difficulty: {difficulty}

Requirements:
- Clear lesson title and objective
- Simple, engaging explanation of the topic
- 5-7 key points/concepts
- 2-3 real-world examples that students can relate to
- Vocabulary terms with definitions
- Brief recap/summary at the end
- Discussion questions ({num_questions} questions)
{MATH_NOTATION_INSTRUCTIONS}
Format the output as clean, structured text suitable for teacher reference or student handout."""

def post_process_math(text):
    """Post-process AI output to ensure proper math notation using Unicode."""
    sup_map = str.maketrans('0123456789+-n', '⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻ⁿ')
    sub_map = str.maketrans('0123456789', '₀₁₂₃₄₅₆₇₈₉')

    # Replace ^n patterns with superscript
    def replace_superscript(m):
        content = m.group(1)
        if content.startswith('{') and content.endswith('}'):
            content = content[1:-1]
        return content.translate(sup_map)

    text = re.sub(r'\^(\{[0-9+\-n]+\}|[0-9+\-n])', replace_superscript, text)

    # Replace _n patterns with subscript (only for digit subscripts)
    def replace_subscript(m):
        content = m.group(1)
        if content.startswith('{') and content.endswith('}'):
            content = content[1:-1]
        return content.translate(sub_map)

    text = re.sub(r'_(\{[0-9]+\}|[0-9])', replace_subscript, text)

    # Replace common fraction patterns
    fraction_map = {
        '1/2': '½', '1/3': '⅓', '2/3': '⅔', '1/4': '¼', '3/4': '¾',
        '1/5': '⅕', '2/5': '⅖', '3/5': '⅗', '4/5': '⅘',
        '1/6': '⅙', '5/6': '⅚', '1/8': '⅛', '3/8': '⅜', '5/8': '⅝', '7/8': '⅞',
    }
    for plain, uni in fraction_map.items():
        text = text.replace(plain, uni)

    # Replace remaining simple fractions with fraction slash
    def replace_fraction(m):
        num, den = m.group(1), m.group(2)
        return f"{num}\u2044{den}"

    text = re.sub(r'(?<!\w)(\d+)/(\d+)(?!\w)', replace_fraction, text)

    # Replace sqrt(...) with √(...)
    text = re.sub(r'sqrt\(([^)]+)\)', r'√(\1)', text, flags=re.IGNORECASE)
    text = re.sub(r'sqrt\{([^}]+)\}', r'√(\1)', text, flags=re.IGNORECASE)
    # Replace cbrt with ∛
    text = re.sub(r'cbrt\(([^)]+)\)', r'∛(\1)', text, flags=re.IGNORECASE)

    # Replace common text math operators
    text = text.replace(' * ', ' × ')
    # Don't replace * in markdown bold contexts
    text = re.sub(r'(?<!\*)\*(?!\*)', '×', text)

    return text

@api_router.post("/generate")
async def generate_content(req: GenerateRequest, request: Request):
    user = await get_optional_user(request)
    if not user:
        await check_guest_limit(request)
    
    prompt_builders = {
        "worksheet": build_worksheet_prompt,
        "quiz": build_quiz_prompt,
        "lesson": build_lesson_prompt,
    }
    builder = prompt_builders.get(req.gen_type, build_worksheet_prompt)
    prompt = builder(req.subject, req.grade_level, req.topic, req.difficulty, req.num_questions)
    
    try:
        chat_completion = groq_client.chat.completions.create(
            messages=[
                {"role": "system", "content": "You are EduForge AI, an expert educational content generator. Create professional, well-formatted educational materials. ALWAYS use proper Unicode math notation: superscripts (x², y³), subscripts (x₁, H₂O), fraction characters (½, ¾), radical signs (√, ∛), and proper symbols (×, ÷, ±, ≤, ≥, π, θ, Δ). NEVER use ^, _, sqrt(), or ASCII approximations."},
                {"role": "user", "content": prompt}
            ],
            model="llama-3.3-70b-versatile",
            temperature=0.7,
            max_tokens=4000,
        )
        content = chat_completion.choices[0].message.content
        # Post-process to ensure proper math notation
        content = post_process_math(content)
    except Exception as e:
        logger.error(f"Groq API error: {e}")
        raise HTTPException(status_code=500, detail=f"AI generation failed: {str(e)}")
    
    # Save for logged-in users
    gen_id = None
    if user:
        gen_doc = {
            "user_id": user["_id"],
            "gen_type": req.gen_type,
            "subject": req.subject,
            "grade_level": req.grade_level,
            "topic": req.topic,
            "difficulty": req.difficulty,
            "num_questions": req.num_questions,
            "content": content,
            "created_at": datetime.now(timezone.utc).isoformat()
        }
        result = await db.generations.insert_one(gen_doc)
        gen_id = str(result.inserted_id)
    
    return {"content": content, "gen_id": gen_id, "gen_type": req.gen_type}

# --- Generations CRUD ---
@api_router.get("/generations")
async def list_generations(request: Request):
    user = await get_current_user(request)
    gens = []
    async for gen in db.generations.find({"user_id": user["_id"]}).sort("created_at", -1).limit(100):
        gens.append({
            "id": str(gen["_id"]),
            "gen_type": gen.get("gen_type"),
            "subject": gen.get("subject"),
            "grade_level": gen.get("grade_level"),
            "topic": gen.get("topic"),
            "difficulty": gen.get("difficulty"),
            "num_questions": gen.get("num_questions"),
            "content": gen.get("content"),
            "created_at": gen.get("created_at"),
        })
    return gens

@api_router.get("/generations/{gen_id}")
async def get_generation(gen_id: str, request: Request):
    user = await get_current_user(request)
    gen = await db.generations.find_one({"_id": ObjectId(gen_id), "user_id": user["_id"]})
    if not gen:
        raise HTTPException(status_code=404, detail="Generation not found")
    return {
        "id": str(gen["_id"]),
        "gen_type": gen.get("gen_type"),
        "subject": gen.get("subject"),
        "grade_level": gen.get("grade_level"),
        "topic": gen.get("topic"),
        "difficulty": gen.get("difficulty"),
        "num_questions": gen.get("num_questions"),
        "content": gen.get("content"),
        "created_at": gen.get("created_at"),
    }

@api_router.delete("/generations/{gen_id}")
async def delete_generation(gen_id: str, request: Request):
    user = await get_current_user(request)
    result = await db.generations.delete_one({"_id": ObjectId(gen_id), "user_id": user["_id"]})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Generation not found")
    return {"message": "Deleted"}

# --- Export ---
DEJAVU_REGULAR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
DEJAVU_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

class StyledPDF(FPDF):
    def __init__(self, doc_title="EduForge AI"):
        super().__init__()
        self._doc_title = doc_title
        # Register Unicode-capable DejaVu Sans fonts
        self.add_font("DejaVu", "", DEJAVU_REGULAR)
        self.add_font("DejaVu", "B", DEJAVU_BOLD)

    def header(self):
        self.set_fill_color(124, 58, 237)
        self.rect(0, 0, 210, 4, 'F')
        self.set_fill_color(245, 245, 250)
        self.rect(0, 4, 210, 18, 'F')
        self.set_font("DejaVu", "B", 9)
        self.set_text_color(124, 58, 237)
        self.set_y(7)
        self.cell(0, 6, "EduForge AI", align="L")
        self.set_font("DejaVu", "", 8)
        self.set_text_color(130, 130, 140)
        self.cell(0, 6, datetime.now(timezone.utc).strftime("%B %d, %Y"), align="R")
        self.ln(14)

    def footer(self):
        self.set_y(-15)
        self.set_font("DejaVu", "", 8)
        self.set_text_color(160, 160, 170)
        self.cell(0, 10, f"Page {self.page_no()}/{{nb}}", align="C")

@api_router.post("/export/pdf")
async def export_pdf(req: ExportRequest):
    pdf = StyledPDF(doc_title=req.title)
    pdf.alias_nb_pages()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=20)

    # Title section
    pdf.set_fill_color(248, 246, 255)
    pdf.rect(10, pdf.get_y(), 190, 16, 'F')
    pdf.set_font("DejaVu", "B", 18)
    pdf.set_text_color(40, 20, 80)
    pdf.multi_cell(w=190, h=16, text=req.title, align="C")
    pdf.ln(4)
    pdf.set_draw_color(124, 58, 237)
    pdf.set_line_width(0.5)
    pdf.line(30, pdf.get_y(), 180, pdf.get_y())
    pdf.ln(6)

    pdf.set_text_color(50, 50, 60)
    content_w = 190  # 210mm page - 10mm margins each side
    lines = req.content.split('\n')
    for line in lines:
        stripped = line.strip()
        if not stripped:
            pdf.ln(3)
            continue

        # Reset x to left margin for each line
        pdf.set_x(10)

        if stripped.startswith('### '):
            pdf.ln(3)
            pdf.set_font("DejaVu", "B", 11)
            pdf.set_text_color(80, 50, 140)
            pdf.multi_cell(w=content_w, h=6, text=stripped[4:])
            pdf.ln(1)
            pdf.set_text_color(50, 50, 60)
            continue
        if stripped.startswith('## '):
            pdf.ln(4)
            pdf.set_font("DejaVu", "B", 13)
            pdf.set_text_color(60, 30, 120)
            pdf.multi_cell(w=content_w, h=7, text=stripped[3:])
            y = pdf.get_y()
            pdf.set_draw_color(190, 170, 230)
            pdf.set_line_width(0.3)
            pdf.line(10, y, 80, y)
            pdf.ln(2)
            pdf.set_text_color(50, 50, 60)
            continue
        if stripped.startswith('# '):
            pdf.ln(5)
            pdf.set_font("DejaVu", "B", 15)
            pdf.set_text_color(40, 20, 80)
            pdf.multi_cell(w=content_w, h=8, text=stripped[2:])
            y = pdf.get_y()
            pdf.set_draw_color(124, 58, 237)
            pdf.set_line_width(0.4)
            pdf.line(10, y, 100, y)
            pdf.ln(3)
            pdf.set_text_color(50, 50, 60)
            continue

        # Horizontal rule
        if stripped.startswith('---'):
            pdf.ln(3)
            pdf.set_draw_color(200, 200, 210)
            pdf.set_line_width(0.2)
            pdf.line(10, pdf.get_y(), 200, pdf.get_y())
            pdf.ln(3)
            continue

        # Bold-only lines
        if stripped.startswith('**') and stripped.endswith('**'):
            pdf.set_font("DejaVu", "B", 10)
            pdf.multi_cell(w=content_w, h=5.5, text=stripped.strip('*'))
            pdf.set_font("DejaVu", "", 10)
            continue

        # Bullet points
        if stripped.startswith('- ') or stripped.startswith('* '):
            pdf.set_font("DejaVu", "", 10)
            pdf.set_x(14)
            pdf.set_text_color(50, 50, 60)
            pdf.multi_cell(w=186, h=5.5, text="\u2022  " + stripped[2:])
            continue

        # Numbered items (e.g., "1.", "2)")
        num_match = re.match(r'^(\d+[\.\)])\s*(.*)', stripped)
        if num_match:
            pdf.set_font("DejaVu", "B", 10)
            pdf.set_text_color(50, 50, 60)
            pdf.multi_cell(w=content_w, h=5.5, text=num_match.group(1) + "  " + num_match.group(2))
            pdf.set_font("DejaVu", "", 10)
            continue

        # Letter options (A), B), etc.)
        letter_match = re.match(r'^([A-Da-d][\.\)])\s*(.*)', stripped)
        if letter_match:
            pdf.set_font("DejaVu", "", 10)
            pdf.set_x(18)
            pdf.set_text_color(50, 50, 60)
            pdf.multi_cell(w=182, h=5.5, text=stripped)
            continue

        # Regular paragraph
        pdf.set_font("DejaVu", "", 10)
        pdf.set_text_color(50, 50, 60)
        pdf.multi_cell(w=content_w, h=5.5, text=stripped)

    buf = io.BytesIO()
    pdf.output(buf)
    buf.seek(0)

    safe_filename = sanitize_filename(req.title)
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe_filename}.pdf"'}
    )

@api_router.post("/export/docx")
async def export_docx(req: ExportRequest):
    doc = Document()

    # Style the document
    style = doc.styles['Normal']
    font = style.font
    font.name = 'Calibri'
    font.size = Pt(11)
    font.color.rgb = RGBColor(50, 50, 60)

    # Title
    title_para = doc.add_heading(req.title, level=0)
    title_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for run in title_para.runs:
        run.font.color.rgb = RGBColor(40, 20, 80)

    # Subtitle line
    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = sub.add_run("Generated by EduForge AI")
    run.font.size = Pt(9)
    run.font.color.rgb = RGBColor(130, 130, 140)
    run.font.italic = True

    # Content
    for line in req.content.split('\n'):
        line = line.strip()
        if not line:
            doc.add_paragraph("")
            continue
        if line.startswith('# '):
            h = doc.add_heading(line[2:], level=1)
            for run in h.runs:
                run.font.color.rgb = RGBColor(40, 20, 80)
        elif line.startswith('## '):
            h = doc.add_heading(line[3:], level=2)
            for run in h.runs:
                run.font.color.rgb = RGBColor(60, 30, 120)
        elif line.startswith('### '):
            h = doc.add_heading(line[4:], level=3)
            for run in h.runs:
                run.font.color.rgb = RGBColor(80, 50, 140)
        elif line.startswith('**') and line.endswith('**'):
            p = doc.add_paragraph()
            run = p.add_run(line.strip('*'))
            run.bold = True
            run.font.color.rgb = RGBColor(40, 20, 80)
        elif line.startswith('- ') or line.startswith('* '):
            p = doc.add_paragraph(line[2:], style='List Bullet')
        else:
            doc.add_paragraph(line)

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)

    safe_filename = sanitize_filename(req.title)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{safe_filename}.docx"'}
    )

@api_router.post("/export/pptx")
async def export_pptx(req: ExportRequest):
    prs = Presentation()
    prs.slide_width = PptxInches(13.333)
    prs.slide_height = PptxInches(7.5)

    # Color constants
    PURPLE = PptxRGBColor(124, 58, 237)
    DARK_PURPLE = PptxRGBColor(40, 20, 80)
    LIGHT_GRAY = PptxRGBColor(80, 80, 100)
    BODY_COLOR = PptxRGBColor(50, 50, 60)

    def add_bg(slide, r, g, b):
        background = slide.background
        fill = background.fill
        fill.solid()
        fill.fore_color.rgb = PptxRGBColor(r, g, b)

    def add_accent_bar(slide):
        shape = slide.shapes.add_shape(
            1, Emu(0), Emu(0), prs.slide_width, PptxInches(0.08)
        )
        shape.fill.solid()
        shape.fill.fore_color.rgb = PURPLE
        shape.line.fill.background()

    # --- Title slide ---
    slide = prs.slides.add_slide(prs.slide_layouts[6])  # blank
    add_bg(slide, 250, 248, 255)
    add_accent_bar(slide)

    # Title text
    txBox = slide.shapes.add_textbox(PptxInches(1), PptxInches(2.2), PptxInches(11.333), PptxInches(2))
    tf = txBox.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = req.title
    p.font.size = PptxPt(40)
    p.font.bold = True
    p.font.color.rgb = DARK_PURPLE
    p.alignment = PP_ALIGN.CENTER

    # Subtitle
    p2 = tf.add_paragraph()
    p2.text = "Generated by EduForge AI"
    p2.font.size = PptxPt(16)
    p2.font.color.rgb = LIGHT_GRAY
    p2.font.italic = True
    p2.alignment = PP_ALIGN.CENTER

    # --- Content slides ---
    lines = req.content.split('\n')
    current_slide = None
    current_tf = None
    line_count_on_slide = 0
    MAX_LINES = 14

    def new_content_slide(heading_text=""):
        nonlocal current_slide, current_tf, line_count_on_slide
        current_slide = prs.slides.add_slide(prs.slide_layouts[6])
        add_bg(current_slide, 255, 255, 255)
        add_accent_bar(current_slide)

        if heading_text:
            hBox = current_slide.shapes.add_textbox(PptxInches(0.8), PptxInches(0.4), PptxInches(11.733), PptxInches(0.8))
            htf = hBox.text_frame
            htf.word_wrap = True
            hp = htf.paragraphs[0]
            hp.text = heading_text
            hp.font.size = PptxPt(28)
            hp.font.bold = True
            hp.font.color.rgb = DARK_PURPLE
            y_start = PptxInches(1.4)
        else:
            y_start = PptxInches(0.5)

        cBox = current_slide.shapes.add_textbox(PptxInches(0.8), y_start, PptxInches(11.733), PptxInches(5.8))
        current_tf = cBox.text_frame
        current_tf.word_wrap = True
        line_count_on_slide = 0
        return current_tf

    current_heading = ""
    for line in lines:
        stripped = line.strip()
        if not stripped:
            if current_tf:
                p = current_tf.add_paragraph()
                p.space_before = PptxPt(4)
            continue

        # Major headings start new slides
        if stripped.startswith('# ') and not stripped.startswith('## '):
            current_heading = stripped[2:]
            new_content_slide(current_heading)
            continue

        if stripped.startswith('## '):
            current_heading = stripped[3:]
            new_content_slide(current_heading)
            continue

        if stripped.startswith('### '):
            if not current_tf or line_count_on_slide > MAX_LINES - 3:
                new_content_slide()
            p = current_tf.add_paragraph()
            p.text = stripped[4:]
            p.font.size = PptxPt(18)
            p.font.bold = True
            p.font.color.rgb = PURPLE
            p.space_before = PptxPt(10)
            line_count_on_slide += 2
            continue

        # Need a slide if we don't have one
        if not current_tf:
            new_content_slide(current_heading)

        # Check if we need a new slide
        if line_count_on_slide >= MAX_LINES:
            new_content_slide(current_heading + " (cont.)" if current_heading else "")

        # Bold lines
        if stripped.startswith('**') and stripped.endswith('**'):
            p = current_tf.add_paragraph()
            p.text = stripped.strip('*')
            p.font.size = PptxPt(14)
            p.font.bold = True
            p.font.color.rgb = DARK_PURPLE
            p.space_before = PptxPt(6)
            line_count_on_slide += 1
            continue

        # Bullets
        if stripped.startswith('- ') or stripped.startswith('* '):
            p = current_tf.add_paragraph()
            p.text = stripped[2:]
            p.font.size = PptxPt(13)
            p.font.color.rgb = BODY_COLOR
            p.level = 1
            p.space_before = PptxPt(3)
            line_count_on_slide += 1
            continue

        # Separator
        if stripped.startswith('---'):
            p = current_tf.add_paragraph()
            p.text = "___________________________"
            p.font.size = PptxPt(8)
            p.font.color.rgb = PptxRGBColor(200, 200, 210)
            p.alignment = PP_ALIGN.CENTER
            line_count_on_slide += 1
            continue

        # Regular text
        p = current_tf.add_paragraph()
        p.text = stripped
        p.font.size = PptxPt(13)
        p.font.color.rgb = BODY_COLOR
        p.space_before = PptxPt(2)
        line_count_on_slide += 1

    buf = io.BytesIO()
    prs.save(buf)
    buf.seek(0)

    safe_filename = sanitize_filename(req.title)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        headers={"Content-Disposition": f'attachment; filename="{safe_filename}.pptx"'}
    )

# --- Health ---
@api_router.get("/")
async def root():
    return {"message": "EduForge AI API"}

# Include router
app.include_router(api_router)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.environ.get("FRONTEND_URL", "http://localhost:3000"), os.environ.get("CORS_ORIGINS", "*")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Startup
@app.on_event("startup")
async def startup():
    await db.users.create_index("email", unique=True)
    await db.login_attempts.create_index("identifier")
    await db.guest_usage.create_index("fingerprint")
    await db.generations.create_index("user_id")
    # Seed admin
    admin_email = os.environ.get("ADMIN_EMAIL", "admin@eduforge.com")
    admin_password = os.environ.get("ADMIN_PASSWORD", "admin123")
    existing = await db.users.find_one({"email": admin_email})
    if not existing:
        hashed = hash_password(admin_password)
        await db.users.insert_one({
            "email": admin_email,
            "password_hash": hashed,
            "name": "Admin",
            "role": "admin",
            "created_at": datetime.now(timezone.utc).isoformat()
        })
        logger.info(f"Admin user created: {admin_email}")
    elif not verify_password(admin_password, existing["password_hash"]):
        await db.users.update_one({"email": admin_email}, {"$set": {"password_hash": hash_password(admin_password)}})
        logger.info("Admin password updated")
    # Write test credentials
    os.makedirs("/app/memory", exist_ok=True)
    with open("/app/memory/test_credentials.md", "w") as f:
        f.write(f"# Test Credentials\n\n## Admin\n- Email: {admin_email}\n- Password: {admin_password}\n- Role: admin\n\n## Auth Endpoints\n- POST /api/auth/register\n- POST /api/auth/login\n- POST /api/auth/logout\n- GET /api/auth/me\n- POST /api/auth/refresh\n")

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
