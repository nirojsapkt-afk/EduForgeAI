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
from docx.shared import Pt, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH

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

Format the output as clean, structured text suitable for teacher reference or student handout."""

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
                {"role": "system", "content": "You are EduForge AI, an expert educational content generator. Create professional, well-formatted educational materials."},
                {"role": "user", "content": prompt}
            ],
            model="llama-3.3-70b-versatile",
            temperature=0.7,
            max_tokens=4000,
        )
        content = chat_completion.choices[0].message.content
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
    generations = await db.generations.find(
        {"user_id": user["_id"]},
        {"_id": 0, "user_id": 0}
    ).sort("created_at", -1).to_list(100)
    # We need the _id for individual access, let's include it as 'id'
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
class UnicodePDF(FPDF):
    def header(self):
        pass

@api_router.post("/export/pdf")
async def export_pdf(req: ExportRequest):
    pdf = UnicodePDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)
    
    # Use built-in font that handles basic characters
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, req.title, ln=True, align="C")
    pdf.ln(5)
    
    pdf.set_font("Helvetica", "", 10)
    # Clean content for PDF compatibility
    clean_content = req.content.encode('latin-1', 'replace').decode('latin-1')
    pdf.multi_cell(0, 6, clean_content)
    
    buf = io.BytesIO()
    pdf.output(buf)
    buf.seek(0)
    
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{req.title}.pdf"'}
    )

@api_router.post("/export/docx")
async def export_docx(req: ExportRequest):
    doc = Document()
    
    # Title
    title_para = doc.add_heading(req.title, level=0)
    title_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    # Content
    for line in req.content.split('\n'):
        line = line.strip()
        if not line:
            doc.add_paragraph("")
            continue
        if line.startswith('# '):
            doc.add_heading(line[2:], level=1)
        elif line.startswith('## '):
            doc.add_heading(line[3:], level=2)
        elif line.startswith('### '):
            doc.add_heading(line[4:], level=3)
        elif line.startswith('**') and line.endswith('**'):
            p = doc.add_paragraph()
            run = p.add_run(line.strip('*'))
            run.bold = True
        else:
            doc.add_paragraph(line)
    
    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{req.title}.docx"'}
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
