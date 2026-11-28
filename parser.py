import re
import pdfplumber
import spacy

# Use the small English model when installed; fall back to a blank tokenizer.
try:
    NLP = spacy.load("en_core_web_sm")
except OSError:
    NLP = spacy.blank("en")

SKILLS = [
    "python", "java", "javascript", "html", "css", "sql", "postgresql",
    "mysql", "flask", "django", "react", "node.js", "git", "docker",
    "machine learning", "data analysis", "excel", "communication",
]

EDUCATION_TERMS = [
    "bachelor", "b.tech", "btech", "master", "m.tech", "mtech",
    "b.sc", "m.sc", "degree", "university", "college", "diploma",
]

def extract_pdf_text(file_stream):
    """Extract selectable text from every page of a PDF."""
    page_text = []
    with pdfplumber.open(file_stream) as pdf:
        for page in pdf.pages:
            page_text.append(page.extract_text() or "")
    text = "\n".join(page_text).strip()
    if not text:
        raise ValueError("No selectable text found. This may be a scanned PDF; OCR is not included.")
    return text

def parse_resume(text):
    """Extract starter fields. These heuristics should be reviewed by a human."""
    email_match = re.search(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", text, re.I)
    phone_match = re.search(r"(?<!\w)(?:\+?\d[\d\s().-]{7,}\d)(?!\w)", text)

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    # A simple first-line guess; real resumes vary, so users should verify it.
    name = lines[0][:120] if lines and len(lines[0].split()) <= 5 else ""
    # Prefer a PERSON entity when the trained spaCy model is available.
    doc = NLP(text[:100000])
    person_entities = [ent.text.strip() for ent in doc.ents if ent.label_ == "PERSON"]
    if person_entities:
        name = person_entities[0][:120]

    lower_text = text.lower()
    skills = sorted({skill for skill in SKILLS if skill in lower_text})
    education_lines = [
        line for line in lines
        if any(term in line.lower() for term in EDUCATION_TERMS)
    ]

    return {
        "full_name": name,
        "email": email_match.group(0) if email_match else "",
        "phone": phone_match.group(0).strip() if phone_match else "",
        "skills": skills,
        "education": education_lines[:8],
    }
