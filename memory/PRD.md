# EduForge AI - Product Requirements Document

## Original Problem Statement
Build a web app called "EduForge AI" for educators to instantly generate high-quality teaching materials (worksheets, quizzes, lesson summaries) using AI. Dark purple/blue gradient UI. Groq API with LLaMA 3.3. JWT auth + guest mode (3 free generations). Saved generations on dashboard. PDF/Word/PowerPoint export. Proper math notation (superscripts, subscripts, fractions, radicals). No pricing pages. Unlimited for logged-in users.

## Architecture
- **Backend**: FastAPI + MongoDB + Groq API (LLaMA 3.3 70B)
- **Frontend**: React + Tailwind CSS + Shadcn UI
- **Auth**: JWT httpOnly cookies (email/password)
- **Exports**: PDF (fpdf2 + DejaVu Sans), DOCX (python-docx), PPTX (python-pptx)

## User Personas
- **Teachers/Tutors**: Generate worksheets, quizzes, lesson summaries quickly
- **Guest Users**: Try 3 free generations before signing up
- **Registered Users**: Unlimited generations, saved to dashboard

## Core Requirements
- AI Worksheet Generator (multiple choice + short answer)
- AI Quiz Generator (with answer key, difficulty scaling)
- Lesson Summary Generator (key points, examples, vocabulary)
- Question count slider (5-30)
- Copy to clipboard, PDF/Word/PowerPoint download
- Math notation: Unicode superscripts/subscripts, fractions, radicals
- Dark purple/blue gradient UI with sidebar navigation
- Guest mode (3 free) → unlimited after login

## What's Been Implemented (April 2026)
- Full JWT auth (register, login, logout, me, refresh, brute force protection)
- Admin seeding
- 3 AI generator endpoints via Groq LLaMA 3.3
- Post-processing for proper math notation (^→², _→₁, fractions, radicals)
- PDF export with Unicode support (DejaVu Sans font, styled headers)
- DOCX export with styled headings
- PPTX export with slide layout and accent styling
- Dashboard with saved generations (view, delete, re-download)
- Guest tracking (3 free generations)
- Sidebar navigation (responsive, mobile sheet)
- Dark theme (#09090B) with violet/blue gradient accents

## P0 (Done)
- [x] AI generation (worksheet, quiz, lesson)
- [x] Auth (JWT email/password)
- [x] Export (PDF, DOCX, PPTX)
- [x] Math notation support
- [x] Dashboard with saved generations
- [x] Guest mode with limit

## P1 (Next)
- [ ] Google OAuth (Emergent-managed)
- [ ] Generation history search/filter
- [ ] Favorite/bookmark generations

## P2 (Future)
- [ ] Custom templates
- [ ] Collaborative sharing (share worksheet link)
- [ ] Bulk export (multiple generations)
- [ ] Print-optimized CSS view
