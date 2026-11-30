# -*- coding: utf-8 -*-
"""New-student welcome package (Falah Academy, 2026-2027) — the generator, used by
  * scripts/onboard.py (the "Onboard new students" job: one click on Accept -> Enroll, phase 53), and
  * the hub's scripts/make-welcome-package.py (the same package by hand on the President's PC).

Parts: 01 Welcome Letter, 02 Family Portal Login (temporary password), 03 <grade> Supply List,
04 Family Orientation Guide, 05 Medical & Allergy Form, 06 Photo Video Media Consent Form,
07 Point of Contact & Emergency Contact Form (05-07 pre-filled with name, grade, date of birth),
and one merged "<name> - New Student Package (print).pdf".

Templates (logo, welcome-letter letterhead, supply lists) are not in this repository: call
set_assets(folder) first. The PC uses records/12_Admissions/.../Welcome Package Assets; the job
downloads them from the private portal bucket "onboarding-assets" (ASSET_FILES).
This file holds no student or family data.
"""
import datetime as dt, glob, os, sys
import pymupdf, qrcode
from PIL import Image as PImage
from pypdf import PdfReader, PdfWriter
from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

ASSET_FILES = ["logo.jpg", "Falah_Academy_Welcome_Letter_v6.pdf", "Falah_Academy_Supply_Lists_Pre-K_KG_Grade1_2026-2027.pdf"]
A = LOGO = WELCOME_TPL = SUPPLY_TPL = None


def set_assets(folder):
    """Point the generator at the folder holding ASSET_FILES."""
    global A, LOGO, WELCOME_TPL, SUPPLY_TPL
    A = folder
    LOGO, WELCOME_TPL, SUPPLY_TPL = (os.path.join(folder, f) for f in ASSET_FILES)
    missing = [f for f in ASSET_FILES if not os.path.exists(os.path.join(folder, f))]
    if missing:
        raise FileNotFoundError("welcome package templates missing: " + ", ".join(missing))


def dejavu_dir():
    """DejaVu Sans for the welcome letter: matplotlib's copy on Windows, the system fonts on Linux."""
    pats = [os.path.join(sys.prefix, "Lib", "site-packages", "matplotlib", "mpl-data", "fonts", "ttf"),
            os.path.join(sys.prefix, "lib", "python3*", "site-packages", "matplotlib", "mpl-data", "fonts", "ttf"),
            "/usr/share/fonts/truetype/dejavu"]
    for p in pats:
        for d in glob.glob(p):
            if os.path.exists(os.path.join(d, "DejaVuSans.ttf")) and os.path.exists(os.path.join(d, "DejaVuSans-Bold.ttf")):
                return d
    raise FileNotFoundError("DejaVuSans.ttf not found (install matplotlib, or fonts-dejavu-core on Linux)")


PORTAL = "https://falahacademywa.org/platform/"
YEAR = "2026-2027"

GRADES = {  # short -> (letter text, supply-list page, subjects line)
    "Pre-K": ("Pre-Kindergarten", 0, "Qur'an, Islamic Studies, early literacy, numbers and creative learning"),
    "KG": ("Kindergarten", 1, "Qur'an, Islamic Studies, Mathematics, English Language Arts and Science"),
    "Grade 1": ("Grade 1", 2, "Qur'an, Islamic Studies, Mathematics, English Language Arts and Science"),
}

# Remaining 2026-27 dates, from the published calendar
# (records/15_Operations/04. Academic Calendars/02. Published Calendars/02. 2026-2027).
KEY_DATES = [
    (dt.date(2026, 11, 11), "Wed, Nov 11", "Veterans Day — no school"),
    (dt.date(2026, 11, 18), "Wed, Nov 18", "PTA meeting"),
    (dt.date(2026, 11, 26), "Nov 26 – 27", "Thanksgiving break — no school"),
    (dt.date(2026, 12, 24), "Dec 24 – Jan 3", "Winter break — no school"),
    (dt.date(2027, 1, 18), "Mon, Jan 18", "Martin Luther King Jr. Day — no school"),
    (dt.date(2027, 2, 7), "About Feb 7*", "Ramadan begins — school hours 9:30 AM – 2:00 PM"),
    (dt.date(2027, 3, 1), "Mar 1 – 14*", "Eid / Spring break — no school"),
    (dt.date(2027, 5, 6), "Thu, May 6", "PTA meeting"),
    (dt.date(2027, 5, 15), "May 15 – 18*", "Eid al-Adha break — no school"),
    (dt.date(2027, 5, 31), "Mon, May 31", "Memorial Day — no school"),
    (dt.date(2027, 6, 24), "Thu, Jun 24", "Last day of school"),
]

NAVY = HexColor("#1e2a4a"); GOLD = HexColor("#c9a227"); GRAY = HexColor("#5f6368")
DARK = HexColor("#202124"); CREAM = HexColor("#fdf6e3"); LINK = HexColor("#0b57d0")
PALEGOLD = HexColor("#e8d9a8"); SOFT = HexColor("#f4f6fb"); LINE = HexColor("#b5b5b5"); BLUE = HexColor("#2f6fd6")
W, H = letter; M = 0.6 * inch


def para(c, text, x, y, width, font="Helvetica", size=10.5, leading=None, color=DARK):
    leading = leading or size * 1.35
    c.setFont(font, size); c.setFillColor(color)
    for ln in simpleSplit(text, font, size, width):
        c.drawString(x, y, ln); y -= leading
    return y


def footer(c, page=""):
    c.setFillColor(NAVY); c.roundRect(M, 0.38 * inch, W - 2 * M, 0.3 * inch, 5, stroke=0, fill=1)
    c.setFillColor(white); c.setFont("Helvetica-Bold", 8); c.drawString(M + 0.15 * inch, 0.48 * inch, "Falah Academy | Kent, Washington")
    c.setFont("Helvetica", 8); c.drawCentredString(W / 2 + 0.5 * inch, 0.48 * inch, "falahacademywa.org  |  (301) 919-0106")
    if page: c.drawRightString(W - M - 0.15 * inch, 0.48 * inch, page)


# ---------------- 1. welcome letter: the v6 letterhead, variable text re-set ----------------
def welcome_letter(path, S):
    fd = dejavu_dir()
    reg, bold = os.path.join(fd, "DejaVuSans.ttf"), os.path.join(fd, "DejaVuSans-Bold.ttf")
    blue, ink = (0x17 / 255, 0x4f / 255, 0x86 / 255), (0x22 / 255, 0x22 / 255, 0x22 / 255)
    freg, fbold = pymupdf.Font(fontfile=reg), pymupdf.Font(fontfile=bold)

    def wrap(text, font, size, width):
        lines, cur = [], ""
        for w in text.split():
            t = (cur + " " + w).strip()
            if font.text_length(t, size) <= width: cur = t
            else: lines.append(cur); cur = w
        return lines + ([cur] if cur else [])

    doc = pymupdf.open(WELCOME_TPL); page = doc[0]
    keep = {"Welcome to the Falah Academy Family!", "A Special Welcome for", "Muneeb Abbasi", "Principal, Falah Academy"}
    for b in page.get_text("dict")["blocks"]:
        if b["type"] != 0: continue
        for l in b["lines"]:
            for s in l["spans"]:
                if s["text"].strip() and s["text"].strip() not in keep:
                    r = pymupdf.Rect(s["bbox"]); r.x0 -= 1; r.x1 += 1
                    page.add_redact_annot(r, fill=False)
    page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE, graphics=pymupdf.PDF_REDACT_LINE_ART_NONE)
    page.insert_font(fontname="DVS", fontfile=reg); page.insert_font(fontname="DVSB", fontfile=bold)

    def put(x, y, text, size, b=False, color=ink):
        page.insert_text((x, y), text, fontname="DVSB" if b else "DVS", fontsize=size, color=color)

    def center(y, text, size, b=False, color=ink):
        f = fbold if b else freg; put(306 - f.text_length(text, size) / 2, y, text, size, b, color)

    center(276.6, S["short"], 17.5, b=True, color=blue)
    center(298.2, f"{S['grade']}  •  Academic Year {YEAR}", 9.8)
    put(67, 377.2, f"Dear {S['salutation']} & Family,", 9.8, b=True)
    y, X, WIDTH = 399.0, 67, 478
    paras = [
        f"Welcome to Falah Academy! We are delighted to welcome {S['first']} to our {S['grade']} family and honored to partner with you in {S['pronoun']} educational and Islamic journey.",
        "At Falah Academy, we strive to create a joyful, caring, and faith-centered environment where children grow in knowledge, confidence, kindness, and character. We look forward to a year filled with learning, friendships, Qur'an, creativity, and wonderful memories.",
        f"May Allah bless {S['first']} with beneficial knowledge, excellent character, happiness, and success. We pray this school year is filled with barakah for {S['first']} and your entire family.",
    ]
    for p in paras:
        for ln in wrap(p, freg, 9.3, WIDTH): put(X, y, ln, 9.3); y += 13.0
        y += 7.0
    y += 5.8
    put(X, y, "We are so happy to have you as part of the Falah Academy family!", 9.6, b=True, color=blue); y += 23.2
    put(X, y, "With warm du'as,", 9.4)
    assert y < 562, "body overflows into the signature block"
    doc.save(path, garbage=3, deflate=True); doc.close()


# ---------------- 2. Family Portal login letter: login details + install the phone app ----------------
# Since 2026-11-26 the portal is also a phone app (falahacademywa.org/app, Add to Home Screen);
# President 2026-11-28: the letter tells first-time families how to get the app AND gives the
# username and temporary password. The QR code opens the /app page.
APP_URL = "https://falahacademywa.org/app"


def portal_letter(path, S, tmp):
    qr = qrcode.QRCode(border=2, box_size=10); qr.add_data(APP_URL); qr.make(fit=True)
    qrp = os.path.join(tmp, "qr_app.png"); qr.make_image(fill_color="#1e2a4a", back_color="white").save(qrp)
    RED = HexColor("#e2261d")
    c = canvas.Canvas(path, pagesize=letter); c.setTitle(f"Family Portal Login - {S['short']}")
    c.setFillColor(NAVY); c.rect(0, H - 1.05 * inch, W, 1.05 * inch, stroke=0, fill=1)
    c.setFillColor(GOLD); c.rect(0, H - 1.12 * inch, W, 0.07 * inch, stroke=0, fill=1)
    c.setFillColor(white); c.setFont("Helvetica-Bold", 20); c.drawString(M, H - 0.58 * inch, "Falah Academy")
    c.setFont("Helvetica", 12.5); c.drawString(M, H - 0.85 * inch, "The Falah App & Family Portal — Your Login Details  ·  2026–2027")
    y = H - 1.45 * inch
    c.setFillColor(NAVY); c.setFont("Helvetica-Bold", 13.5); c.drawString(M, y, f"Assalamu Alaikum, {S['parent']}!"); y -= 0.25 * inch
    intro = (f"Your Family Portal account is ready. Put the free Falah app on your phone to follow {S['short']}'s school life — "
             "attendance, class updates, Qur'an progress, fees and receipts, the school calendar — and get school alerts as notifications.")
    y = para(c, intro, M, y, W - 2 * M, size=10.8, leading=14); y -= 0.1 * inch

    # login box + QR
    box_h, box_w = 1.78 * inch, W - 2 * M
    c.setFillColor(CREAM); c.roundRect(M, y - box_h, box_w, box_h, 10, stroke=0, fill=1)
    c.setStrokeColor(GOLD); c.setLineWidth(1.2); c.roundRect(M, y - box_h, box_w, box_h, 10, stroke=1, fill=0)
    bx = M + 0.25 * inch
    c.setFillColor(NAVY); c.setFont("Helvetica-Bold", 12.5); c.drawString(bx, y - 0.3 * inch, "Your login — keep this safe")
    c.setFillColor(GRAY); c.setFont("Helvetica", 10.5)
    c.drawString(bx, y - 0.58 * inch, "Username (your email):"); c.drawString(bx, y - 0.98 * inch, "Temporary password:")
    c.setFillColor(DARK); c.setFont("Courier-Bold", 13)
    c.drawString(bx, y - 0.77 * inch, S["email"]); c.drawString(bx, y - 1.18 * inch, S["temp_pw"])
    c.setFillColor(HexColor("#8a6d1a")); c.setFont("Helvetica-Oblique", 9.3)
    c.drawString(bx, y - 1.42 * inch, "Type the password exactly as shown (capital and small letters matter).")
    c.drawString(bx, y - 1.6 * inch, "The first time you sign in, you will choose your own new password.")
    qs = 1.38 * inch; qx = W - M - qs - 0.2 * inch
    c.drawImage(qrp, qx, y - qs - 0.08 * inch, width=qs, height=qs)
    c.setFillColor(NAVY); c.setFont("Helvetica-Bold", 9); c.drawCentredString(qx + qs / 2, y - qs - 0.24 * inch, "Scan to get the app")
    y -= box_h + 0.32 * inch

    def step_title(y, n, text):
        c.setFillColor(RED); c.circle(M + 0.13 * inch, y + 0.05 * inch, 0.14 * inch, stroke=0, fill=1)
        c.setFillColor(white); c.setFont("Helvetica-Bold", 12); c.drawCentredString(M + 0.13 * inch, y + 0.005 * inch, str(n))
        c.setFillColor(NAVY); c.setFont("Helvetica-Bold", 13); c.drawString(M + 0.4 * inch, y, text)
        return y - 0.27 * inch

    def numbered(x, y, items, width, size=10, lead=12.8):
        for i, s in enumerate(items, 1):
            c.setFillColor(NAVY); c.setFont("Helvetica-Bold", size); c.drawString(x, y, f"{i}.")
            y = para(c, s, x + 0.2 * inch, y, width - 0.2 * inch, size=size, leading=lead); y -= 0.05 * inch
        return y

    # STEP 1: install
    y = step_title(y, 1, "Get the Falah app on your phone  (free · no app store · 1 minute)")
    col_w = (W - 2 * M - 0.25 * inch) / 2; ph = 1.72 * inch
    cols = [("iPhone  —  use Safari", [
                "Scan the QR code above with the Camera (or open falahacademywa.org/app in Safari).",
                "Tap “Open the Family Portal”.",
                "Tap the Share button (the square with an arrow pointing up), then “Add to Home Screen”, then “Add”."]),
            ("Android  —  use Chrome", [
                "Scan the QR code above with the Camera (or open falahacademywa.org/app in Chrome).",
                "Tap “Open the Family Portal”.",
                "Tap “Install” on the blue banner (or Chrome’s three-dot menu, then “Add to Home screen”, then “Install”)."])]
    for k, (title, items) in enumerate(cols):
        x = M + k * (col_w + 0.25 * inch)
        c.setFillColor(SOFT); c.roundRect(x, y - ph + 0.12 * inch, col_w, ph, 8, stroke=0, fill=1)
        c.setFillColor(NAVY); c.setFont("Helvetica-Bold", 11); c.drawString(x + 0.15 * inch, y - 0.1 * inch, title)
        numbered(x + 0.15 * inch, y - 0.34 * inch, items, col_w - 0.3 * inch, size=9.8, lead=12.4)
    y -= ph + 0.22 * inch

    # STEP 2: first sign-in
    y = step_title(y, 2, "Sign in for the first time")
    y = numbered(M + 0.4 * inch, y, [
        "Open the Falah app from your Home Screen (the Falah Academy logo).",
        "Enter your username and temporary password from the gold box above, then tap “Sign in”.",
        "Choose your own new password when asked. From then on, sign in with your email and your new password.",
        "When the app offers school alerts, tap “Turn on” and then “Allow”, so announcements, class updates and receipts reach your phone."],
        W - 2 * M - 0.4 * inch, size=10.3, lead=13.3)
    y -= 0.12 * inch

    # what's inside + computer
    c.setFillColor(SOFT); c.roundRect(M, y - 1.1 * inch, W - 2 * M, 1.12 * inch, 8, stroke=0, fill=1)
    yy = y - 0.24 * inch
    c.setFillColor(NAVY); c.setFont("Helvetica-Bold", 10.5); c.drawString(M + 0.2 * inch, yy, "Inside the app:")
    para(c, "Home (announcements and class updates)  ·  Progress (attendance, Qur'an notes)  ·  Fees (paid, due, receipts)  ·  "
            "Calendar (holidays and events)  ·  Profile (contacts, medical information and allergies).",
         M + 1.3 * inch, yy, W - 2 * M - 1.5 * inch, size=9.8, leading=12.6)
    yy -= 0.62 * inch
    c.setFillColor(NAVY); c.setFont("Helvetica-Bold", 10.5); c.drawString(M + 0.2 * inch, yy, "On a computer:")
    x0 = M + 1.3 * inch
    c.setFillColor(DARK); c.setFont("Helvetica", 9.8); c.drawString(x0, yy, "go to ")
    x0 += c.stringWidth("go to ", "Helvetica", 9.8)
    c.setFillColor(LINK); c.setFont("Helvetica-Bold", 10.5); c.drawString(x0, yy, "falahacademywa.org/platform")
    x0 += c.stringWidth("falahacademywa.org/platform", "Helvetica-Bold", 10.5)
    c.setFillColor(DARK); c.setFont("Helvetica", 9.8); c.drawString(x0, yy, "  and sign in with the same email and password.")
    y -= 1.36 * inch

    c.setFillColor(GRAY); c.setFont("Helvetica-Oblique", 10)
    c.drawString(M, y, "Forgot your password? Tap “Forgot password?” on the sign-in screen. Need help? Call or WhatsApp the")
    c.drawString(M, y - 0.17 * inch, "office — we're happy to set up the app with you at drop-off or pick-up.")
    c.setFont("Helvetica-Bold", 8.5); c.drawString(M, 0.62 * inch, "Please keep this letter private — it contains your password.")
    c.setFont("Helvetica", 8.5); c.drawString(M, 0.45 * inch, "Falah Academy  |  Kent, WA  |  falahacademywa@gmail.com  |  (301) 919-0106")
    c.showPage(); c.save()


# ---------------- 3. supply list: the grade's page, first-day box re-set to the start date ----------------
def supply_list(path, S):
    src = pymupdf.open(SUPPLY_TPL)
    doc = pymupdf.open(); doc.insert_pdf(src, from_page=S["supply_page"], to_page=S["supply_page"]); page = doc[0]
    hits = {}
    for b in page.get_text("dict")["blocks"]:
        if b["type"] != 0: continue
        for l in b["lines"]:
            for s in l["spans"]:
                t = s["text"].strip()
                if t in ("FIRST DAY", "OF SCHOOL") or t.startswith("Wednesday, August 26"):
                    hits[t[:9]] = pymupdf.Rect(s["bbox"])
    if S["start"] > dt.date(2026, 8, 26) and len(hits) == 3:
        for r in hits.values():
            page.add_redact_annot(r + (-1, 0, 1, 0), fill=False)
        page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE, graphics=pymupdf.PDF_REDACT_LINE_ART_NONE)
        pill = hits["FIRST DAY"] | hits["OF SCHOOL"]; cx = (pill.x0 + pill.x1) / 2
        for txt, rr in (("START", hits["FIRST DAY"]), ("DATE", hits["OF SCHOOL"])):
            wdt = pymupdf.get_text_length(txt, fontname="hebo", fontsize=10)
            page.insert_text((cx - wdt / 2, rr.y1 - 2.2), txt, fontname="hebo", fontsize=10, color=(1, 1, 1))
        d = hits["Wednesday"]
        page.insert_text((d.x0, d.y1 - 2.4), S["start"].strftime("%A, %B ") + str(S["start"].day) + S["start"].strftime(", %Y"),
                         fontname="hebo", fontsize=11, color=(0x0b / 255, 0x2d / 255, 0x50 / 255))
    doc.save(path, garbage=3, deflate=True); doc.close(); src.close()


# ---------------- 4. family orientation guide (2 pages) ----------------
def orientation_guide(path, S):
    c = canvas.Canvas(path, pagesize=letter); c.setTitle(f"Family Orientation Guide - {S['short']}")
    X = M; WD = W - 2 * M

    def header(sub):
        top = H - 0.45 * inch; h = 1.0 * inch
        c.setFillColor(NAVY); c.roundRect(M, top - h, WD, h, 8, stroke=0, fill=1)
        c.setFillColor(white); c.roundRect(M + 0.1 * inch, top - h + 0.1 * inch, 0.8 * inch, h - 0.2 * inch, 6, stroke=0, fill=1)
        c.drawImage(LOGO, M + 0.15 * inch, top - h + 0.15 * inch, width=0.7 * inch, height=h - 0.3 * inch, preserveAspectRatio=True, mask="auto")
        tx = M + 1.1 * inch
        c.setFillColor(white); c.setFont("Helvetica-Bold", 17); c.drawString(tx, top - 0.4 * inch, "Family Orientation Guide")
        c.setFont("Helvetica", 9.8); c.drawString(tx, top - 0.61 * inch, sub)
        c.setFillColor(PALEGOLD); c.setFont("Helvetica-Oblique", 8.8); c.drawString(tx, top - 0.81 * inch, f"Academic Year {YEAR}")
        return top - h - 0.25 * inch

    def section(y, title):
        c.setFillColor(NAVY); c.setFont("Helvetica-Bold", 12); c.drawString(X, y, title)
        c.setStrokeColor(GOLD); c.setLineWidth(1); c.line(X, y - 0.08 * inch, W - M, y - 0.08 * inch)
        return y - 0.3 * inch

    def bullets(y, items, size=9.8, lead=12.8):
        for it in items:
            c.setFillColor(GOLD); c.circle(X + 0.08 * inch, y + 0.035 * inch, 0.03 * inch, stroke=0, fill=1)
            y = para(c, it, X + 0.22 * inch, y, WD - 0.22 * inch, size=size, leading=lead) - 0.04 * inch
        return y - 0.06 * inch

    # ---- page 1 ----
    y = header(f"For the family of {S['short']}  ·  {S['grade']}")
    h = 0.62 * inch
    c.setFillColor(CREAM); c.roundRect(X, y - h, WD, h, 8, stroke=0, fill=1)
    c.setFillColor(NAVY); c.setFont("Helvetica-Bold", 11.5)
    c.drawString(X + 0.2 * inch, y - 0.25 * inch, f"{S['first']}'s first day:  " + S["start"].strftime("%A, %B ") + str(S["start"].day) + S["start"].strftime(", %Y"))
    c.setFillColor(DARK); c.setFont("Helvetica", 9.5)
    c.drawString(X + 0.2 * inch, y - 0.47 * inch, f"Classroom: {S['grade']}  ·  Al Huda Islamic Center, 25650 101st Ave SE, Kent, WA 98030")
    y -= h + 0.3 * inch

    y = section(y, "School days & hours")
    y = bullets(y, [
        "Monday to Thursday, 9:00 AM – 2:00 PM. During Ramadan: 9:30 AM – 2:00 PM.",
        "Please arrive between 8:50 and 9:00 AM. Qur'an class begins promptly at 9:00 AM, and late arrivals miss part of the lesson.",
        "Pick-up begins at 2:00 PM. Please be on time; late pick-ups disrupt the end of the day.",
    ])
    y = section(y, "Drop-off & pick-up")
    y = bullets(y, [
        "Drop your child off through the sisters' entrance of Al-Huda Masjid, directly into the classroom.",
        "Pick up from the sisters' side of Al-Huda Masjid.",
        "If someone other than a parent will pick up, tell the class teacher on WhatsApp beforehand. For a new or unfamiliar person, please share their ID with the teacher in advance.",
    ])
    y = section(y, "Parking & safety")
    y = bullets(y, [
        "Park only in marked spaces; never stop in driving lanes or unmarked areas, and do not block other vehicles.",
        "Drive slowly, put the phone away in the parking lot, and check carefully for children when backing out.",
        "Walk young children from the car to the entrance. Do not use disabled or Imam-reserved spaces unless authorized.",
        "Be mindful and respectful of community members coming for prayers.",
    ])
    y = section(y, "What to bring")
    bullets(y, [
        "Every day: backpack, lunch and snack box, and a spill-proof water bottle, all labeled with your child's name.",
        f"On the first day: the items on the enclosed {S['grade_short']} Supply List" + (", and the three signed forms from this package." if S.get("forms") else "."),
        f"What {S['first']} will learn this year: {S['subjects']}.",
    ])
    footer(c, "1 / 2"); c.showPage()

    # ---- page 2 ----
    y = header(f"For the family of {S['short']}  ·  {S['grade']}")
    y = section(y, "Staying connected")
    y = bullets(y, [
        "WhatsApp: you will be added to two groups — one with your class teacher and the official Falah Academy announcements group. Urgent notices come by WhatsApp.",
        "Family Portal (falahacademywa.org/platform): attendance, class updates and homework, Qur'an progress, the school calendar and announcements. Your login letter is enclosed.",
        "Email: falahacademywa@gmail.com. Please make sure we always have your current phone number and email.",
    ])
    y = section(y, "Your first-week checklist")
    checklist = [
        "Sign in to the Family Portal and create your own password.",
        "Open Family Information and check your phone numbers, address and emergency contacts.",
        ("Fill in and sign the three enclosed forms — Medical & Allergy Information, Photo, Video & Media Consent, and Point of Contact & Emergency Contact — and return them to the office on the first day. We enter them into the portal for you."
         if S.get("forms") else
         "Complete the three online forms: Allergy Information, Medical Information, and Photo, Video & Media Consent. The portal reminds you until all three are done."),
        "Send the office a copy of your child's birth certificate and immunization record (Certificate of Immunization Status), if not already submitted with the application.",
        "Label all supplies and bring them on the first day.",
        "Save the school phone number and join both WhatsApp groups.",
    ]
    for it in checklist:
        c.setStrokeColor(NAVY); c.setLineWidth(0.9); c.setFillColor(white); c.rect(X + 0.02 * inch, y - 0.02 * inch, 0.13 * inch, 0.13 * inch, stroke=1, fill=1)
        y = para(c, it, X + 0.28 * inch, y, WD - 0.28 * inch, size=9.8, leading=12.8) - 0.07 * inch
    y -= 0.12 * inch
    if S.get("tuition"):
        y = section(y, "Tuition")
        y = bullets(y, [f"${S['tuition']:,.0f} per month, due by the 5th, by Zelle to falahacademywa@gmail.com or by cheque payable to Falah Academy. "
                        "The portal shows what is due under Fees."])
    y = section(y, "Key dates for the rest of the year")
    rows = [r for r in KEY_DATES if r[0] >= S["start"]]
    rh = 0.215 * inch
    for i, (_, d, what) in enumerate(rows):
        if i % 2 == 0:
            c.setFillColor(SOFT); c.rect(X, y - 0.06 * inch, WD, rh, stroke=0, fill=1)
        c.setFillColor(NAVY); c.setFont("Helvetica-Bold", 9.5); c.drawString(X + 0.12 * inch, y, d)
        c.setFillColor(DARK); c.setFont("Helvetica", 9.5); c.drawString(X + 1.65 * inch, y, what)
        y -= rh
    c.setFillColor(GRAY); c.setFont("Helvetica-Oblique", 8.5)
    c.drawString(X, y - 0.02 * inch, "* Islamic dates depend on moon sighting; we will confirm them on WhatsApp. Full calendar: falahacademywa.org/calendar.html")
    y -= 0.42 * inch
    h = 0.78 * inch
    c.setFillColor(CREAM); c.roundRect(X, y - h, WD, h, 8, stroke=0, fill=1)
    c.setFillColor(NAVY); c.setFont("Helvetica-Bold", 11); c.drawString(X + 0.2 * inch, y - 0.27 * inch, "Questions? We are always happy to help.")
    c.setFillColor(DARK); c.setFont("Helvetica", 9.8)
    c.drawString(X + 0.2 * inch, y - 0.5 * inch, "Phone / WhatsApp (301) 919-0106  ·  falahacademywa@gmail.com  ·  falahacademywa.org")
    c.setFillColor(GRAY); c.setFont("Helvetica-Oblique", 9.2)
    c.drawString(X + 0.2 * inch, y - 0.68 * inch, "JazakAllahu Khair for choosing Falah Academy — Falah Academy Administration")
    assert y - h > 0.8 * inch, "page 2 overflows the footer"
    footer(c, "2 / 2"); c.showPage(); c.save()


# ---------------- 5-7. the three paper forms (design of the Sept-2026 packages) ----------------
def form_header(c, title, sub, two_line=False):
    top = H - 0.45 * inch; h = 1.0 * inch
    c.setFillColor(NAVY); c.roundRect(M, top - h, W - 2 * M, h, 8, stroke=0, fill=1)
    c.setFillColor(white); c.roundRect(M + 0.1 * inch, top - h + 0.1 * inch, 0.8 * inch, h - 0.2 * inch, 6, stroke=0, fill=1)
    c.drawImage(LOGO, M + 0.15 * inch, top - h + 0.15 * inch, width=0.7 * inch, height=h - 0.3 * inch, preserveAspectRatio=True, mask="auto")
    tx = M + 1.1 * inch; c.setFillColor(white)
    if two_line:
        c.setFont("Helvetica-Bold", 15.5)
        for i, ln in enumerate(title.split("\n")): c.drawString(tx, top - 0.33 * inch - i * 0.24 * inch, ln)
        c.setFillColor(PALEGOLD); c.setFont("Helvetica-Bold", 8.5); c.drawString(tx, top - 0.84 * inch, sub)
    else:
        c.setFont("Helvetica-Bold", 16.5); c.drawString(tx, top - 0.38 * inch, title)
        c.setFont("Helvetica", 9.5); c.drawString(tx, top - 0.58 * inch, sub)
        c.setFillColor(PALEGOLD); c.setFont("Helvetica-Oblique", 8.5); c.drawString(tx, top - 0.78 * inch, f"Academic Year {YEAR}")
    return top - h - 0.18 * inch


def callout(c, y, pill, note):
    h = 0.64 * inch; pw = 1.75 * inch
    c.setStrokeColor(GOLD); c.setLineWidth(1.2); c.setFillColor(white); c.roundRect(M, y - h, W - 2 * M, h, 8, stroke=1, fill=1)
    c.setFillColor(GOLD); c.roundRect(M, y - h, pw, h, 8, stroke=0, fill=1)
    c.rect(M + pw - 10, y - h, 10, h, stroke=0, fill=1)
    c.setFillColor(white); c.setFont("Helvetica-Bold", 8.5)
    lines = pill.split("\n"); yy = y - h / 2 + (len(lines) - 1) * 0.075 * inch - 0.03 * inch
    for ln in lines: c.drawCentredString(M + pw / 2, yy, ln); yy -= 0.15 * inch
    para(c, note, M + pw + 0.15 * inch, y - 0.2 * inch, W - 2 * M - pw - 0.3 * inch, size=9, leading=11.5)
    return y - h - 0.22 * inch


def fsection(c, y, title):
    c.setFillColor(NAVY); c.setFont("Helvetica-Bold", 11); c.drawString(M, y, title)
    c.setStrokeColor(GOLD); c.setLineWidth(1); c.line(M, y - 0.08 * inch, W - M, y - 0.08 * inch)
    return y - 0.32 * inch


def field(c, x, y, label, value="", width=3 * inch, lw=1.15 * inch):
    c.setFillColor(DARK); c.setFont("Helvetica-Bold", 9); c.drawString(x, y, label)
    c.setStrokeColor(LINE); c.setLineWidth(0.6); c.line(x + lw, y - 0.035 * inch, x + width, y - 0.035 * inch)
    if value:
        c.setFont("Helvetica", 10.5); c.setFillColor(NAVY); c.drawString(x + lw + 0.06 * inch, y + 0.01 * inch, value)


def checkbox(c, x, y, label, checked=False, size=0.13 * inch, bold=False):
    c.setStrokeColor(DARK); c.setLineWidth(0.8); c.setFillColor(white); c.rect(x, y - 0.015 * inch, size, size, stroke=1, fill=1)
    if checked:
        c.setStrokeColor(NAVY); c.setLineWidth(1.5)
        c.line(x + 2, y - 0.015 * inch + 2, x + size - 2, y - 0.015 * inch + size - 2)
        c.line(x + 2, y - 0.015 * inch + size - 2, x + size - 2, y - 0.015 * inch + 2)
    f = "Helvetica-Bold" if bold else "Helvetica"
    c.setFillColor(DARK); c.setFont(f, 9.5); c.drawString(x + size + 0.07 * inch, y, label)
    return x + size + 0.07 * inch + c.stringWidth(label, f, 9.5) + 0.3 * inch


def rules(c, y, n, gap=0.27 * inch, x0=None, x1=None):
    x0 = M if x0 is None else x0; x1 = W - M if x1 is None else x1
    c.setStrokeColor(LINE); c.setLineWidth(0.5)
    for i in range(n): c.line(x0, y - i * gap, x1, y - i * gap)
    return y - n * gap - 0.05 * inch


def yesno(c, x, y, question):
    c.setFillColor(DARK); c.setFont("Helvetica-Bold", 9.5); c.drawString(x, y, question)
    xx = x + c.stringWidth(question, "Helvetica-Bold", 9.5) + 0.2 * inch
    xx = checkbox(c, xx, y, "Yes"); checkbox(c, xx - 0.1 * inch, y, "No")


def medical_form(path, S):
    c = canvas.Canvas(path, pagesize=letter); c.setTitle(f"Medical & Allergy Form - {S['short']}")
    y = form_header(c, "MEDICAL & ALLERGY INFORMATION FORM", "Health | Allergies | Medication | Emergency Information")
    y = callout(c, y, "RETURN ON THE\nFIRST DAY OF SCHOOL", "Please complete, sign and return this form to the office on your child's first day. Complete one form for each student.")
    y = fsection(c, y, "STUDENT INFORMATION")
    field(c, M, y, "Student Full Name", S["full"], width=W - 2 * M, lw=1.3 * inch); y -= 0.32 * inch
    half = M + 3.55 * inch
    field(c, M, y, "Date of Birth", S["dob"], width=3.3 * inch, lw=1.3 * inch); field(c, half, y, "Grade / Class", S["grade"], width=W - M - half, lw=0.95 * inch); y -= 0.32 * inch
    field(c, M, y, "Physician / Doctor", "", width=3.3 * inch, lw=1.3 * inch); field(c, half, y, "Phone Number", "", width=W - M - half, lw=0.95 * inch); y -= 0.45 * inch
    y = fsection(c, y, "ALLERGY INFORMATION")
    yesno(c, M, y, "1. Does your child have any known allergies?"); y -= 0.32 * inch
    for lab in ["Food Allergy - please list specific foods:", "Medication Allergy:", "Other Allergy:"]:
        checkbox(c, M, y, lab, bold=True); y -= 0.27 * inch; y = rules(c, y, 1); y -= 0.05 * inch
    c.setFillColor(DARK); c.setFont("Helvetica-Bold", 9.5); c.drawString(M, y, "Please describe the reaction and necessary treatment:"); y -= 0.27 * inch
    y = rules(c, y, 2); y -= 0.2 * inch
    y = fsection(c, y, "MEDICAL CONDITIONS")
    yesno(c, M, y, "2. Does your child have any medical conditions we should be aware of?"); y -= 0.26 * inch
    c.setFillColor(DARK); c.setFont("Helvetica-Bold", 9.5); c.drawString(M, y, "If yes, please describe:"); y -= 0.27 * inch
    y = rules(c, y, 4)
    footer(c, "Page 1 of 2"); c.showPage()
    # page 2
    y = form_header(c, "MEDICAL & ALLERGY INFORMATION FORM", "Health | Allergies | Medication | Emergency Information")
    for title, q, prompt, n in [("MEDICATION DURING SCHOOL HOURS", "3. Does your child require medication during school hours?", "If yes, please list the medication and instructions:", 3),
                                ("EMERGENCY MEDICATION", "4. Does your child carry or require emergency medication such as an inhaler or EpiPen?", "If yes, please provide details and instructions:", 3),
                                ("DIETARY RESTRICTIONS / FOOD SENSITIVITIES", "5. Does your child have any dietary restrictions or food sensitivities?", "If yes, please specify:", 2)]:
        y = fsection(c, y, title); yesno(c, M, y, q); y -= 0.26 * inch
        c.setFillColor(DARK); c.setFont("Helvetica-Bold", 9.5); c.drawString(M, y, prompt); y -= 0.27 * inch
        y = rules(c, y, n); y -= 0.18 * inch
    y = fsection(c, y, "EMERGENCY INFORMATION")
    c.setFillColor(DARK); c.setFont("Helvetica", 9.5); c.drawString(M, y, "Primary emergency contact if the parent or guardian is unavailable:"); y -= 0.3 * inch
    field(c, M, y, "Name", "", width=3.3 * inch, lw=0.8 * inch); field(c, half, y, "Phone", "", width=W - M - half, lw=0.6 * inch); y -= 0.32 * inch
    field(c, M, y, "Relationship", "", width=3.3 * inch, lw=0.8 * inch); y -= 0.42 * inch
    y = fsection(c, y, "CONSENT & ACKNOWLEDGEMENT")
    bh = 0.78 * inch
    c.setStrokeColor(GOLD); c.setLineWidth(1); c.setFillColor(white); c.roundRect(M, y - bh + 0.12 * inch, W - 2 * M, bh, 6, stroke=1, fill=1)
    yy = para(c, "I certify that the information provided on this form is accurate and complete. I understand that it is my responsibility to update Falah Academy with any changes to my child's medical or allergy information.", M + 0.12 * inch, y - 0.08 * inch, W - 2 * M - 0.24 * inch, size=9, leading=11.5)
    para(c, "In the event of a medical emergency, I authorize Falah Academy staff to seek appropriate medical care for my child if I cannot be reached immediately.", M + 0.12 * inch, yy - 0.04 * inch, W - 2 * M - 0.24 * inch, size=9, leading=11.5)
    y -= bh + 0.2 * inch
    field(c, M, y, "Parent / Guardian Name", "", width=3.9 * inch, lw=1.55 * inch); field(c, M + 4.2 * inch, y, "Date", "", width=W - M - (M + 4.2 * inch), lw=0.45 * inch); y -= 0.4 * inch
    field(c, M, y, "Signature", "", width=3.9 * inch, lw=1.55 * inch)
    footer(c, "Page 2 of 2"); c.showPage(); c.save()


def consent_form(path, S):
    c = canvas.Canvas(path, pagesize=letter); c.setTitle(f"Photo Video Media Consent - {S['short']}")
    y = form_header(c, "PHOTO, VIDEO & MEDIA CONSENT FORM", "Photographs | Video | Audio | Student Work")
    y = callout(c, y, "COMPLETE ONE\nFORM PER STUDENT", "Falah Academy may photograph or record students during classroom activities, presentations, Islamic programs, celebrations, field trips, graduation, and other school events. This form also covers student artwork, projects, and short quotations.")
    y = fsection(c, y, "STUDENT INFORMATION")
    field(c, M, y, "Student Full Name", S["full"], width=W - 2 * M, lw=1.3 * inch); y -= 0.32 * inch
    c.setFillColor(DARK); c.setFont("Helvetica-Bold", 9); c.drawString(M, y, "Grade")
    xx = M + 1.3 * inch
    for g in GRADES: xx = checkbox(c, xx, y, g, checked=(g == S["grade_short"]))
    y -= 0.42 * inch
    y = fsection(c, y, "MEDIA CONSENT - CHECK ONE BOX IN EACH ROW")
    c1, cy, cn = 1.75 * inch, 0.5 * inch, 0.5 * inch; tw = W - 2 * M; c2 = tw - c1 - cy - cn; rh = 0.44 * inch; hh = 0.26 * inch
    x0 = M; c.setFillColor(GOLD); c.rect(x0, y - hh, c1, hh, stroke=0, fill=1)
    c.setFillColor(NAVY); c.rect(x0 + c1, y - hh, c2 + cy + cn, hh, stroke=0, fill=1)
    c.setFillColor(white); c.setFont("Helvetica-Bold", 8.5)
    c.drawString(x0 + 0.08 * inch, y - 0.18 * inch, "MEDIA USE"); c.drawString(x0 + c1 + 0.08 * inch, y - 0.18 * inch, "EXAMPLES")
    c.drawCentredString(x0 + c1 + c2 + cy / 2, y - 0.18 * inch, "YES"); c.drawCentredString(x0 + c1 + c2 + cy + cn / 2, y - 0.18 * inch, "NO")
    y -= hh
    rows = [("Internal school use", "Classroom displays, student projects, internal school presentations, and staff use."),
            ("Private parent communication", "School email, private parent portal, and official class or announcement WhatsApp groups."),
            ("Website and printed materials", "Falah Academy website, newsletters, brochures, flyers, posters, and event programs."),
            ("Official social media", "Falah Academy Facebook, Instagram, YouTube, or other official school accounts."),
            ("External community or news media", "Publicity through community partners, newspapers, television, or other news outlets.")]
    c.setStrokeColor(LINE); c.setLineWidth(0.5)
    for i, (use, ex) in enumerate(rows):
        yt = y - i * rh
        c.rect(x0, yt - rh, tw, rh, stroke=1, fill=0)
        c.line(x0 + c1, yt, x0 + c1, yt - rh); c.line(x0 + c1 + c2, yt, x0 + c1 + c2, yt - rh); c.line(x0 + c1 + c2 + cy, yt, x0 + c1 + c2 + cy, yt - rh)
        para(c, use, x0 + 0.08 * inch, yt - 0.19 * inch, c1 - 0.14 * inch, font="Helvetica-Bold", size=8.8, leading=10.5)
        para(c, ex, x0 + c1 + 0.08 * inch, yt - 0.19 * inch, c2 - 0.14 * inch, size=8.8, leading=10.5)
        for bx in (x0 + c1 + c2 + cy / 2, x0 + c1 + c2 + cy + cn / 2):
            c.setStrokeColor(DARK); c.setLineWidth(0.8); c.setFillColor(white); c.rect(bx - 0.065 * inch, yt - rh / 2 - 0.065 * inch, 0.13 * inch, 0.13 * inch, stroke=1, fill=1); c.setStrokeColor(LINE); c.setLineWidth(0.5)
    y -= len(rows) * rh + 0.12 * inch
    para(c, "Materials shared in official parent groups may be saved or forwarded by participants beyond the school's control.", M + 0.1 * inch, y, tw, font="Helvetica-Oblique", size=7.8, color=GRAY); y -= 0.2 * inch
    bh = 0.5 * inch
    c.setStrokeColor(BLUE); c.setLineWidth(1.2); c.setFillColor(white); c.roundRect(M, y - bh, tw, bh, 5, stroke=1, fill=1)
    c.setFillColor(NAVY); c.setFont("Helvetica-Bold", 9.5); c.drawString(M + 0.1 * inch, y - 0.2 * inch, "PUBLIC NAME PREFERENCE")
    xx = checkbox(c, M + 2.2 * inch, y - 0.2 * inch, "Do not use the student's name"); checkbox(c, xx, y - 0.2 * inch, "First name only")
    para(c, "Falah Academy will not publish a student's full name together with a recognizable image in public materials.", M + 0.1 * inch, y - 0.38 * inch, tw - 0.2 * inch, font="Helvetica-Oblique", size=7.8, color=GRAY)
    y -= bh + 0.3 * inch
    y = fsection(c, y, "IMPORTANT INFORMATION")
    bullets = ["Permission is voluntary. Declining permission will not affect enrollment, instruction, or participation in school activities.",
               f"Consent is valid for the {YEAR} academic year unless withdrawn in writing at falahacademywa@gmail.com.",
               "Withdrawal applies to future use. Materials already printed, distributed, downloaded, or shared may not be recoverable.",
               "No payment or compensation will be provided for authorized use."]
    bh = 0.82 * inch
    c.setStrokeColor(GOLD); c.setLineWidth(1); c.setFillColor(white); c.roundRect(M, y - bh + 0.14 * inch, tw, bh, 6, stroke=1, fill=1)
    yy = y - 0.04 * inch
    for b in bullets: yy = para(c, "•  " + b, M + 0.12 * inch, yy, tw - 0.24 * inch, size=8.6, leading=11.2)
    y -= bh + 0.16 * inch
    y = fsection(c, y, "PARENT / LEGAL GUARDIAN AUTHORIZATION")
    y = para(c, "I certify that I am the student's parent or legal guardian and am authorized to provide the selections above.", M, y, tw, size=9.5); y -= 0.12 * inch
    half = M + 3.9 * inch
    field(c, M, y, "Parent Name", "", width=3.6 * inch, lw=0.95 * inch); field(c, half, y, "Relationship", "", width=W - M - half, lw=0.9 * inch); y -= 0.38 * inch
    field(c, M, y, "Signature", "", width=3.6 * inch, lw=0.95 * inch); field(c, half, y, "Date", "", width=W - M - half, lw=0.9 * inch)
    footer(c); c.showPage(); c.save()


def poc_form(path, S):
    c = canvas.Canvas(path, pagesize=letter); c.setTitle(f"Point of Contact Form - {S['short']}")
    y = form_header(c, "POINT OF CONTACT &\nEMERGENCY CONTACT FORM", f"ACADEMIC YEAR {YEAR}", two_line=True)
    tw = W - 2 * M; bh = 0.7 * inch
    c.setStrokeColor(NAVY); c.setLineWidth(1); c.setFillColor(white); c.roundRect(M, y - bh, tw, bh, 6, stroke=1, fill=1)
    c.setFillColor(GRAY); c.setFont("Helvetica-Bold", 8.5); c.drawString(M + 0.15 * inch, y - 0.24 * inch, "STUDENT"); c.drawString(M + 5.3 * inch, y - 0.24 * inch, "GRADE")
    c.setFillColor(NAVY); c.setFont("Helvetica-Bold", 12.5); c.drawString(M + 0.15 * inch, y - 0.5 * inch, S["full"]); c.drawString(M + 5.3 * inch, y - 0.5 * inch, S["grade_short"])
    y -= bh + 0.35 * inch

    def banner(y, t):
        c.setFillColor(GOLD); c.roundRect(M, y - 0.36 * inch, tw, 0.36 * inch, 6, stroke=0, fill=1)
        c.setFillColor(NAVY); c.setFont("Helvetica-Bold", 12); c.drawString(M + 0.15 * inch, y - 0.25 * inch, t)
        return y - 0.36 * inch - 0.28 * inch

    y = banner(y, "1. PRIMARY POINT OF CONTACT")
    y = para(c, "Please select the parent Falah Academy should contact first for routine school matters.", M, y, tw, size=10); y -= 0.3 * inch
    x = M + 0.35 * inch
    xx = checkbox(c, x, y, "Father", bold=True, size=0.16 * inch); xx = checkbox(c, xx + 0.4 * inch, y, "Mother", bold=True, size=0.16 * inch)
    c.setStrokeColor(LINE); c.setLineWidth(0.6); c.line(xx, y - 0.04 * inch, W - M - 0.35 * inch, y - 0.04 * inch)
    c.setFillColor(GRAY); c.setFont("Helvetica-Oblique", 7.5); c.drawString(xx, y - 0.16 * inch, "name"); y -= 0.42 * inch
    field(c, x, y, "Contact Number:", "", width=W - M - 0.35 * inch - x, lw=1.15 * inch); y -= 0.6 * inch
    y = banner(y, "2. EMERGENCY CONTACT")
    y = para(c, "Please provide a trusted adult who may be contacted if the primary contact cannot be reached.", M, y, tw, size=10); y -= 0.32 * inch
    colw = (tw - 0.7 * inch) / 2; xa = M + 0.35 * inch; xb = xa + colw + 0.35 * inch
    top = y
    for lab, lw_ in [("Name:", 0.55 * inch), ("Relationship to Student:", 1.65 * inch), ("Contact Number:", 1.15 * inch)]:
        field(c, xa, y, lab, "", width=colw - 0.15 * inch, lw=lw_); field(c, xb, y, lab, "", width=colw - 0.15 * inch, lw=lw_); y -= 0.42 * inch
    c.setStrokeColor(LINE); c.setLineWidth(0.6); c.line(xa + colw + 0.1 * inch, top + 0.2 * inch, xa + colw + 0.1 * inch, y + 0.25 * inch)
    y -= 0.4 * inch
    c.setFillColor(NAVY); c.setFont("Helvetica-Bold", 10); c.drawString(x, y, "COMPLETED BY PARENT / GUARDIAN"); y -= 0.36 * inch
    field(c, x, y, "Name:", "", width=3.9 * inch, lw=0.55 * inch); field(c, x + 4.2 * inch, y, "Date:", "", width=W - M - 0.35 * inch - (x + 4.2 * inch), lw=0.5 * inch); y -= 0.6 * inch
    c.setFillColor(GRAY); c.setFont("Helvetica", 9); c.drawCentredString(W / 2, y, "Please notify Falah Academy promptly if any contact information changes.")
    footer(c); c.showPage(); c.save()


def make_s(first, last, grade, gender, tuition=0.0, dob=None, full=None, forms=True,
           parent=None, father=None, email=None, temp_pw=None, start=None):
    """The fields every part reads. grade: Pre-K | KG | Grade 1; gender: F | M; dob/start: YYYY-MM-DD."""
    gtext, gpage, subjects = GRADES[grade]
    S = dict(first=first, short=f"{first} {last}", grade=gtext, grade_short=grade, supply_page=gpage,
             subjects=subjects, pronoun="her" if gender == "F" else "his", tuition=tuition, forms=forms,
             full=(full or f"{first} {last}").strip(),
             dob=dt.date.fromisoformat(dob).strftime("%m/%d/%Y") if dob else "")
    if parent is not None:
        S.update(parent=parent, salutation="Br. " + (father or parent), email=(email or "").strip().lower(),
                 temp_pw=temp_pw or "", start=dt.date.fromisoformat(start) if start else None)
    return S


def build(S, out, tmp, login=True, forms_only=False, log=print):
    """Write the parts into `out` and the merged print PDF; returns (part paths, merged path).
    login=False leaves out 02 Family Portal Login (a parent who already has a login)."""
    os.makedirs(out, exist_ok=True); os.makedirs(tmp, exist_ok=True)
    g = S["grade_short"]
    parts = [] if forms_only else [
        ("01 Welcome Letter 2026-2027", lambda p: welcome_letter(p, S)),
        ("02 Family Portal Login", lambda p: portal_letter(p, S, tmp)),
        (f"03 {g} Supply List 2026-2027", lambda p: supply_list(p, S)),
        ("04 Family Orientation Guide 2026-2027", lambda p: orientation_guide(p, S))]
    if not login:
        parts = [x for x in parts if not x[0].startswith("02 ")]
    if S["forms"] or forms_only:
        parts += [("05 Medical & Allergy Form", lambda p: medical_form(p, S)),
                  ("06 Photo Video Media Consent Form", lambda p: consent_form(p, S)),
                  ("07 Point of Contact & Emergency Contact Form", lambda p: poc_form(p, S))]
    paths = []
    for name, fn in parts:
        p = os.path.join(out, f"{S['short']} - {name}.pdf"); fn(p); paths.append(p)
        log("wrote " + os.path.basename(p))
    w = PdfWriter()
    for p in paths:
        for pg in PdfReader(p).pages: w.add_page(pg)
    merged = os.path.join(out, f"{S['short']} - {'Forms' if forms_only else 'New Student Package'} (print).pdf")
    try:
        w.write(merged)
    except PermissionError:  # the old print file is open in a viewer: write beside it instead of failing
        merged = merged[:-4] + f" {dt.date.today():%Y-%m-%d}.pdf"; w.write(merged)
        log("NOTE: the previous print file is open in another program; wrote the new one with today's date instead")
    log(f"wrote {os.path.basename(merged)} ({len(w.pages)} pages)")
    return paths, merged
