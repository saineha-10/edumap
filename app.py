# app.py
import os
import re
import json
import io
import uuid
import tempfile
from datetime import datetime
from dotenv import load_dotenv
from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash, jsonify, send_file
)
from werkzeug.utils import secure_filename
from bson.objectid import ObjectId
from pymongo import MongoClient
import gridfs
import requests
import bcrypt
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from markupsafe import Markup

# -------------------------
# Load environment variables
# -------------------------
load_dotenv()

# -------------------------
# Flask App Configuration
# -------------------------
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "a_really_secret_and_unique_key_here_123456")

# Limit upload size (for safety). GridFS will still accept via memory, but this prevents huge bodies.
MAX_UPLOAD_MB = int(os.environ.get("MAX_UPLOAD_MB", "6"))
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_MB * 1024 * 1024

# -------------------------
# MongoDB Configuration
# -------------------------
MONGO_URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017/?directConnection=true")
client = MongoClient(MONGO_URI)
db = client.myapp
users = db.users
news_collection = db.live_news
progress_collection = db.user_progress
quiz_results = db.quiz_results

# GridFS for profile images
fs = gridfs.GridFS(db)

# -------------------------
# Gemini (Google) Configuration - robust handling
# -------------------------
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "AIzaSyCQv2qX_ATIyckgPOe8SjjDFbfZTd-Egq8")
AI_AVAILABLE = False
MODEL_NAME = None
genai = None

if GEMINI_API_KEY:
    try:
        import google.generativeai as genai_module
        genai = genai_module
        try:
            if hasattr(genai, "configure"):
                genai.configure(api_key=GEMINI_API_KEY)
        except Exception:
            try:
                setattr(genai, "api_key", GEMINI_API_KEY)
            except Exception:
                pass

        candidate_models = [
            "models/gemini-2.5-flash",
            "models/gemini-1.5",
            "gemini-2.1",
            "gemini-1.5"
        ]

        for m in candidate_models:
            try:
                MODEL_NAME = m
                test_prompt = "Say hello."
                test_ok = False

                try:
                    if hasattr(genai, "generate_text"):
                        resp = genai.generate_text(model=MODEL_NAME, input=test_prompt)
                        test_ok = True
                except Exception:
                    test_ok = False

                if not test_ok:
                    try:
                        if hasattr(genai, "TextGeneration"):
                            tg = getattr(genai, "TextGeneration")
                            create = getattr(tg, "create", None)
                            if callable(create):
                                _ = create(model=MODEL_NAME, prompt=test_prompt, max_output_tokens=8)
                                test_ok = True
                    except Exception:
                        test_ok = False

                if not test_ok:
                    try:
                        if hasattr(genai, "GenerativeModel"):
                            gm = genai.GenerativeModel(MODEL_NAME)
                            if hasattr(gm, "generate_content"):
                                _ = gm.generate_content(test_prompt)
                                test_ok = True
                    except Exception:
                        test_ok = False

                if test_ok:
                    AI_AVAILABLE = True
                    print(f"✅ Gemini appears available with model: {MODEL_NAME}")
                    break
            except Exception:
                MODEL_NAME = None
                continue

        if not AI_AVAILABLE:
            print("⚠️ Gemini library present but no working model detected. AI features disabled.")
            MODEL_NAME = None

    except Exception as exc:
        print("⚠️ google.generativeai import/config failed:", exc)
        genai = None
        AI_AVAILABLE = False
        MODEL_NAME = None
else:
    print("ℹ️ GEMINI_API_KEY not provided — AI features disabled.")

# -------------------------
# Helper Functions
# -------------------------
def fetch_latest_news():
    try:
        url = (
            f"https://newsdata.io/api/1/news?apikey=pub_8811b8916e1b4385adef9ebbcf009e94"
            f"&country=in&language=en&q=exam OR scholarship OR job OR admission"
        )
        resp = requests.get(url, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        results = data.get("results", [])
        print(f"Fetched {len(results)} news articles from NewsData.io")
        return results or []
    except Exception as e:
        print("News Fetch Error:", e)
        return []

def ai_filter_news(item):
    if not AI_AVAILABLE or not MODEL_NAME or genai is None:
        return None

    title = item.get("title") or item.get("title_noFormatting") or ""
    summary = item.get("description") or item.get("content") or ""
    link = item.get("link") or item.get("url") or item.get("source_id") or "#"
    if not title.strip():
        return None

    prompt_template = """You are a filter for an education/career portal focused on Indian students. Your task is to determine whether the item below is relevant to students in India, specifically in the context of scholarships, competitive exams, job applications, deadlines, or general education/career information.

Headline: {title}
Summary: {summary}

If relevant, reply with ONE JSON object exactly like this:
{{"relevant": true, "category": "Exam", "summary": "Short one-line summary for display."}}
or {{"relevant": true, "category": "Scholarship", "summary": "Short one-line summary for display."}}
or {{"relevant": true, "category": "Job", "summary": "Short one-line summary for display."}}
or {{"relevant": true, "category": "Deadline", "summary": "Short one-line summary for display."}}
or {{"relevant": true, "category": "Info", "summary": "Short one-line summary for display."}}

If not relevant, reply with: {{"relevant": false}}

Do not output any other text please.
"""

    prompt = prompt_template.format(title=title, summary=summary)

    try:
        reply_text = None
        try:
            if hasattr(genai, "generate_text"):
                resp = genai.generate_text(model=MODEL_NAME, input=prompt)
                reply_text = getattr(resp, "text", None)
                if not reply_text and isinstance(resp, dict):
                    if "candidates" in resp and resp["candidates"]:
                        reply_text = resp["candidates"][0].get("content") or resp["candidates"][0].get("text")
        except Exception:
            reply_text = None

        if not reply_text and hasattr(genai, "TextGeneration"):
            try:
                tg = getattr(genai, "TextGeneration")
                create = getattr(tg, "create", None)
                if callable(create):
                    resp = create(model=MODEL_NAME, prompt=prompt, max_output_tokens=200)
                    if isinstance(resp, dict):
                        if "candidates" in resp and resp["candidates"]:
                            reply_text = resp["candidates"][0].get("content") or resp["candidates"][0].get("text")
                        elif "output" in resp and isinstance(resp["output"], list) and resp["output"]:
                            reply_text = resp["output"][0].get("content") or resp["output"][0].get("text")
                    else:
                        reply_text = getattr(resp, "text", None)
            except Exception:
                reply_text = None

        if not reply_text and hasattr(genai, "GenerativeModel"):
            try:
                gm = genai.GenerativeModel(MODEL_NAME)
                if hasattr(gm, "generate_content"):
                    resp = gm.generate_content(prompt)
                    reply_text = getattr(resp, "text", None) or getattr(resp, "content", None)
            except Exception:
                reply_text = None

        if not reply_text:
            print("Gemini returned no usable text for AI filter.")
            return None

        reply = reply_text.strip()
        json_match = re.search(r'\{.*\}', reply, flags=re.DOTALL)
        if not json_match:
            print("AI response did not contain JSON:", reply)
            return None

        json_str = json_match.group()
        json_str = re.sub(r',\s*}', '}', json_str)
        json_str = re.sub(r',\s*]', ']', json_str)
        parsed = json.loads(json_str)

        if parsed.get("relevant"):
            return {
                "title": title[:240],
                "summary": parsed.get("summary", summary[:497] + "..." if len(summary) > 500 else summary),
                "category": parsed.get("category", "Info"),
                "link": link,
                "date_added": datetime.utcnow(),
                "ai_filtered": True
            }

    except json.JSONDecodeError as e:
        print("JSON decode error while parsing AI response:", e)
        print("AI reply text was:", reply_text if 'reply_text' in locals() else "N/A")
    except Exception as e:
        print("Gemini filter error:", e)
        if 'reply_text' in locals():
            print("AI reply text:", reply_text)
    return None

def simple_keyword_filter(item):
    title = item.get("title") or item.get("title_noFormatting") or ""
    description = item.get("description") or item.get("content") or ""
    link = item.get("link") or item.get("url") or item.get("source_id") or "#"
    text = (title + " " + description).lower()
    education_keywords = [
        'exam', 'scholarship', 'job', 'admission', 'career', 'recruitment',
        'gate', 'upsc', 'ssc', 'cat', 'jee', 'neet', 'board', 'result',
        'internship', 'placement', 'campus', 'college', 'university',
        'application', 'deadline', 'notification', 'vacancy', 'hiring',
        'engineering', 'medical', 'mbbs', 'btech', 'degree', 'diploma',
        'entrance', 'test', 'interview', 'selection', 'opportunity'
    ]
    if any(keyword in text for keyword in education_keywords):
        return {
            "title": title[:240],
            "summary": description[:500],
            "category": "Info",
            "link": link,
            "date_added": datetime.utcnow(),
            "ai_filtered": False
        }
    return None

def allowed_file(filename):
    if not filename:
        return False
    allowed = {"png", "jpg", "jpeg", "gif", "webp"}
    return "." in filename and filename.rsplit(".", 1)[1].lower() in allowed

def save_image_to_gridfs(file_storage, user_identifier=None):
    try:
        filename = secure_filename(file_storage.filename)
        file_storage.stream.seek(0)
        content = file_storage.read()
        content_type = getattr(file_storage, "mimetype", "application/octet-stream")
        metadata = {"uploaded_by": user_identifier, "timestamp": datetime.utcnow()}
        file_id = fs.put(content, filename=filename, contentType=content_type, metadata=metadata)
        return file_id
    except Exception as e:
        print("GridFS save error:", e)
        return None

def delete_gridfs_file(file_id):
    try:
        if not file_id:
            return
        if isinstance(file_id, str):
            file_id = ObjectId(file_id)
        fs.delete(file_id)
    except Exception as e:
        print("GridFS delete error:", e)

def attach_profile_url(user):
    if not user:
        return user

    try:
        user['_id_str'] = str(user.get('_id'))
    except Exception:
        user['_id_str'] = None

    if user.get("profile_pic_url"):
        return user

    gridfs_id = user.get("profile_pic_gridfs_id") or user.get("profile_pic_gridfs_id_str")
    if gridfs_id:
        try:
            user['profile_pic_url'] = url_for('profile_image', user_id=str(user.get('_id')), _external=False)
        except Exception:
            user['profile_pic_url'] = None
    else:
        user['profile_pic_url'] = None
    return user

def split_text_to_lines(text, max_chars):
    if not text:
        return []
    words = text.split()
    lines, cur = [], ""
    for w in words:
        if len(cur) + len(w) + 1 <= max_chars:
            cur = (cur + " " + w).strip()
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines

def build_prompt(name, email, phone, education, experience, skills, job_description=None):
    job_section = f"\nTailor this resume for job description: {job_description}" if job_description else ""
    return f"""You are an expert resume writer. Generate a clean, well-structured resume text with the following sections: SUMMARY: EXPERIENCE: EDUCATION: SKILLS:

Candidate Info:
Name: {name}
Email: {email}
Phone: {phone}
Education: {education}
Experience: {experience}
Skills: {skills}
{job_section}

Return in this format strictly:
SUMMARY: <text>
EXPERIENCE:
- <bullet 1>
- <bullet 2>
EDUCATION: <text>
SKILLS: skill1, skill2, skill3
""".strip()

# -------------------------
# Routes - Authentication & Core Pages
# -------------------------
@app.route("/")
def root():
    if "user" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("edumap_landing"))

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")
        email = request.form.get("email", "").strip().lower()

        if not username or not password or not email:
            flash("Please provide username, email, and password", "error")
            return redirect(url_for("register"))

        if users.find_one({"email": email}):
            flash("User Mail already exists", "error")
            return redirect(url_for("register"))

        hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())
        users.insert_one({
            "username": username,
            "email": email,
            "password": hashed,
            "current_status": None,
            "join_date": datetime.utcnow()
        })
        flash("Registration successful. Please log in.", "success")
        return redirect(url_for("login"))
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = users.find_one({"email": email})
        if user and bcrypt.checkpw(password.encode("utf-8"), user["password"]):
            session["user"] = email
            session["user_id"] = str(user["_id"])
            flash("Logged in successfully", "success")
            return redirect(url_for("dashboard"))
        flash("Invalid username or password", "error")
        return redirect(url_for("login"))
    return render_template("login.html")

@app.route("/dashboard")
def dashboard():
    if "user" not in session:
        return redirect(url_for("login"))
    user = users.find_one({"email": session["user"]})
    user = attach_profile_url(user)

    latest_news = list(news_collection.find().sort("date_added", -1).limit(5))
    for n in latest_news:
        if "date_added" in n and isinstance(n["date_added"], datetime):
            n["date_str"] = n["date_added"].strftime("%d %b %Y, %I:%M %p")
        else:
            n["date_str"] = ""
    progress = progress_collection.find_one({"user_id": ObjectId(session["user_id"])}) or {}
    return render_template("dashboard.html", user=user, username=user.get("username"), news_list=latest_news, progress=progress)

@app.route("/update_status", methods=["POST"])
def update_status():
    if "user_id" not in session:
        flash("Please log in first", "error")
        return redirect(url_for("login"))
    new_status = request.form.get("current_status")
    user_id = session.get("user_id")
    if new_status:
        users.update_one({"_id": ObjectId(user_id)}, {"$set": {"current_status": new_status}})
        flash("Career status updated successfully", "success")
    return redirect(url_for("dashboard"))

@app.route("/update_profile", methods=["GET", "POST"])
def update_profile():
    if "user" not in session:
        flash("Please log in to update your profile", "error")
        return redirect(url_for("login"))
    email = session["user"]
    user = users.find_one({"email": email})
    if not user:
        flash("User not found. Please log in again.", "error")
        session.pop("user", None)
        return redirect(url_for("login"))

    if request.method == "POST":
        new_email = request.form.get("email", "").strip().lower()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        current_status = request.form.get("current_status", "")
        update_data = {}

        pic = request.files.get("profile_pic")
        if pic and pic.filename:
            if not allowed_file(pic.filename):
                flash("Invalid image type. Allowed: png, jpg, jpeg, gif, webp", "error")
                return redirect(url_for("update_profile"))
            prev_file_id = user.get("profile_pic_gridfs_id")
            saved_id = save_image_to_gridfs(pic, user_identifier=str(user.get("_id")))
            if saved_id:
                update_data["profile_pic_gridfs_id"] = saved_id
                try:
                    gfile = fs.get(saved_id)
                    update_data["profile_pic_filename"] = gfile.filename
                    update_data["profile_pic_content_type"] = getattr(gfile, "contentType", None)
                except Exception as e:
                    print("Warning: couldn't read saved GridFS file metadata:", e)
                if prev_file_id:
                    try:
                        prev_obj = prev_file_id if not isinstance(prev_file_id, str) else ObjectId(prev_file_id)
                        if prev_obj and prev_obj != saved_id:
                            delete_gridfs_file(prev_obj)
                    except Exception as e:
                        print("Could not delete previous profile pic:", e)
            else:
                flash("Failed to save uploaded image. Try again.", "error")
                return redirect(url_for("update_profile"))

        if new_email and new_email != email:
            if users.find_one({"email": new_email}):
                flash("That email is already registered.", "error")
                return redirect(url_for("update_profile"))
            update_data["email"] = new_email
            session["user"] = new_email
        if username:
            update_data["username"] = username
        if current_status:
            update_data["current_status"] = current_status
        if password:
            hashed_pw = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())
            update_data["password"] = hashed_pw

        if update_data:
            users.update_one({"_id": user["_id"]}, {"$set": update_data})
            flash("Profile updated successfully!", "success")
            progress_collection.update_one(
                {"user_id": ObjectId(session["user_id"])},
                {"$set": {"profile_completed": True, "profile_timestamp": datetime.utcnow()}},
                upsert=True
            )
        else:
            flash("No changes made.", "info")
        return redirect(url_for("dashboard"))

    return render_template("update_profile.html", user=user)

@app.route("/profile_image/<user_id>")
def profile_image(user_id):
    try:
        if user_id in ('me', 'self') and "user" in session:
            user = users.find_one({"email": session["user"]})
        else:
            user = users.find_one({"_id": ObjectId(user_id)})
        if not user:
            return redirect(url_for('static', filename='img/default_avatar.png'))

        gridfs_id = user.get("profile_pic_gridfs_id")
        if not gridfs_id and user.get("profile_pic_url"):
            return redirect(user.get("profile_pic_url"))

        if not gridfs_id:
            return redirect(url_for('static', filename='img/default_avatar.png'))

        if isinstance(gridfs_id, str):
            gridfs_id = ObjectId(gridfs_id)
        gfile = fs.get(gridfs_id)
        data = gfile.read()
        content_type = getattr(gfile, "contentType", "application/octet-stream")
        response = send_file(io.BytesIO(data), mimetype=content_type, download_name=gfile.filename)
        response.headers['Cache-Control'] = 'public, max-age=3600'
        return response
    except gridfs.NoFile:
        return redirect(url_for('static', filename='img/default_avatar.png'))
    except Exception as e:
        print("Error serving profile image:", e)
        return redirect(url_for('static', filename='img/default_avatar.png'))

# -------------------------
# Routes - News System
# -------------------------
@app.route("/update_news")
def update_news():
    fetched = fetch_latest_news()
    added_ai = 0
    added_simple = 0

    for item in fetched:
        filtered = None
        if AI_AVAILABLE and MODEL_NAME:
            try:
                filtered = ai_filter_news(item)
            except Exception as e:
                print("AI filter failed for item, falling back to keyword filter:", e)
                filtered = None
        if not filtered:
            filtered = simple_keyword_filter(item)
        if filtered:
            if not news_collection.find_one({"title": filtered["title"]}):
                news_collection.insert_one(filtered)
                if filtered.get("ai_filtered"):
                    added_ai += 1
                else:
                    added_simple += 1

    return jsonify({
        "status": "ok",
        "added_ai": added_ai,
        "added_simple": added_simple,
        "total_added": added_ai + added_simple,
        "fetched": len(fetched),
        "ai_enabled": bool(AI_AVAILABLE and MODEL_NAME)
    }), 200

@app.route("/live_news")
def live_news():
    latest = list(news_collection.find().sort("date_added", -1).limit(5))
    for n in latest:
        if "date_added" in n and isinstance(n["date_added"], datetime):
            n["date_str"] = n["date_added"].strftime("%d %b %Y, %I:%M %p")
        else:
            n["date_str"] = ""
    return render_template("live_news.html", news_items=latest)

# -------------------------
# Routes - Static Pages
# -------------------------
@app.route("/after10th")
def after10th():
    return render_template("after_10th.html")

@app.route("/after12th")
def after12th():
    return render_template("after_12th.html")

@app.route("/afterdiploma")
def afterdiploma():
    return render_template("diploma.html")

@app.route("/edumap_landing")
def edumap_landing():
    return render_template("Edumap_landing.html")

@app.route("/aftergraduation")
def aftergraduation():
    return render_template("graduation.html")

@app.route("/afterdiploma/diploma_options")
def diploma_options():
    return render_template("diploma_options.html")

@app.route("/afterdiploma/resources_diploma")
def resources_diploma():
    return render_template("resources_diploma.html")


@app.route("/after10th/streams")
def streams():
    return render_template("streams.html")

@app.route("/after10th/resources")
def resources():
    return render_template("resources.html")

@app.route("/after12th/resources12th")
def resources12th():
    return render_template("resources12th.html")

@app.route("/after12th/courses")
def courses():
    return render_template("courses.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out successfully", "info")
    return redirect(url_for("login"))

@app.route("/resume_builder")
def resume_builder():
    return render_template("resume_builder.html")

@app.route("/linkedin_enhancer")
def linkedin_enhancer():
    return render_template("linkedin_enhancer.html")

@app.route("/career_quiz")
def career_quiz():
    return render_template("career_quiz.html")

@app.route("/competitive_exams")
def competitive_exams():
    return render_template("competitive_exams.html")

@app.route("/scholarship")
def scholarship():
    return render_template("scholarship.html")

@app.route("/study_resources")
def study_resources():
    return render_template("study_resources.html")

@app.route("/quick_links")
def quick_links():
    return render_template("quick_links.html")

@app.route("/overview")
def overview():
    if "user" not in session:
        return redirect(url_for("login"))
    user = users.find_one({"email": session["user"]})
    latest_news = list(news_collection.find().sort("date_added", -1).limit(5))
    for n in latest_news:
        if "date_added" in n and isinstance(n["date_added"], datetime):
            n["date_str"] = n["date_added"].strftime("%d %b %Y, %I:%M %p")
        else:
            n["date_str"] = ""
    return render_template("overview.html", user=user, news_list=latest_news)

# -------------------------
# Routes - Career Quiz System
# -------------------------
QUIZ_QUESTIONS = [
    "I enjoy solving logical and analytical problems.",
    "I like creating or designing new things.",
    "Helping people brings me satisfaction.",
    "I am interested in coding and technology.",
    "I like understanding how machines work.",
    "I enjoy debating or explaining ideas.",
    "I prefer organizing events or leading groups.",
    "I find working with data and numbers exciting.",
    "I am fascinated by biological sciences.",
    "I prefer outdoor and practical tasks.",
    "I like writing, reading, or storytelling.",
    "I enjoy solving real-world problems.",
    "I am interested in financial markets and investments.",
    "I like working in teams and managing people.",
    "I am drawn to creative arts like music or design.",
    "I enjoy performing experiments or doing research.",
    "I want to make a social or environmental impact.",
    "I prefer structured and rule-based tasks.",
    "I like helping others learn new things.",
    "I enjoy working with software or mobile apps.",
    "I prefer fixing and building things.",
    "I love exploring new technologies.",
    "I am curious about how the human mind works.",
    "I like reading about scientific discoveries.",
    "I am good at planning and making decisions.",
    "I prefer interacting with people than working alone.",
    "I enjoy analyzing and interpreting data.",
    "I prefer drawing, designing or creative tasks.",
    "I enjoy learning about medicine and healthcare.",
    "I am curious about business startups."
]

@app.route("/api/quiz/questions")
def get_quiz_questions():
    return jsonify({"questions": QUIZ_QUESTIONS})

@app.route("/api/quiz/analyze", methods=["POST"])
def analyze_quiz():
    if "user_id" not in session:
        return jsonify({"error": "User not logged in"}), 403
    try:
        data = request.get_json()
        answers = data.get("answers", {})
        if not answers:
            return jsonify({"error": "No answers submitted"}), 400

        user_profile_summary = " | ".join([f"Q{i+1}: {ans}" for i, ans in enumerate(answers.values())])

        prompt = f"""You are an AI Career Counselor. Based on the following answers, identify the best-matched career goal among major options (Engineering, Medicine, Design, Business, Law, Teaching, Research, Arts, Government, etc.) and generate a clear roadmap to reach that goal starting from Class 10 in India.

User's Answers: {user_profile_summary}

Format your output strictly as JSON:
{{ "career_goal": "<Career Name>", "summary": "<Why this career fits>", "roadmap": ["After 10th: ...", "After Intermediate: ...", "After Degree: ...", "Job Opportunities: ..."] }}
"""
        parsed_result = None
        ai_text = None

        if AI_AVAILABLE and MODEL_NAME and genai and hasattr(genai, "GenerativeModel"):
            try:
                gm = genai.GenerativeModel(MODEL_NAME)
                resp = gm.generate_content(prompt)
                ai_text = getattr(resp, "text", "") or getattr(resp, "content", "")
                if ai_text:
                    json_match = re.search(r'\{.*\}', ai_text, re.DOTALL)
                    if json_match:
                        json_str = json_match.group()
                        json_str = re.sub(r',\s*}', '}', json_str)
                        json_str = re.sub(r',\s*]', ']', json_str)
                        parsed_result = json.loads(json_str)
            except Exception as e:
                print("Gemini quiz analysis failed:", e)
                parsed_result = None

        if not parsed_result:
            tech_score = sum(1 for i, ans in enumerate(answers.values())
                             if i in [0, 3, 4, 6, 11, 19, 21, 26] and ans in ["Strongly Agree", "Agree"])
            creative_score = sum(1 for i, ans in enumerate(answers.values())
                                 if i in [1, 10, 14, 27] and ans in ["Strongly Agree", "Agree"])
            medical_score = sum(1 for i, ans in enumerate(answers.values())
                                if i in [2, 8, 15, 16, 28] and ans in ["Strongly Agree", "Agree"])
            business_score = sum(1 for i, ans in enumerate(answers.values())
                                 if i in [6, 12, 13, 17, 24, 29] and ans in ["Strongly Agree", "Agree"])

            scores = {"Technology": tech_score, "Creative Arts": creative_score, "Medical": medical_score, "Business": business_score}
            top_career = max(scores, key=scores.get)
            career_map = {
                "Technology": {
                    "career_goal": "Software Engineer",
                    "summary": "Strong analytical thinking and interest in technology.",
                    "roadmap": [
                        "After 10th: Science with Mathematics and Computer Science",
                        "After Intermediate: B.Tech in CS/IT or related",
                        "After Degree: Build projects, internships, learn AI/ML",
                        "Job Opportunities: Software Developer, Data Scientist, AI Engineer"
                    ]
                },
                "Creative Arts": {
                    "career_goal": "Creative Designer",
                    "summary": "Creative thinking and interest in design.",
                    "roadmap": [
                        "After 10th: Choose stream with Art/Design electives",
                        "After Intermediate: Bachelor's in Design/Fine Arts",
                        "After Degree: Build portfolio, internships",
                        "Job Opportunities: UI/UX Designer, Animator, Art Director"
                    ]
                },
                "Medical": {
                    "career_goal": "Medical Professional",
                    "summary": "Interest in biological sciences and helping people.",
                    "roadmap": [
                        "After 10th: Science with Biology",
                        "After Intermediate: Prepare for NEET, pursue MBBS or related",
                        "After Degree: Internship, specialization",
                        "Job Opportunities: Doctor, Researcher, Healthcare Admin"
                    ]
                },
                "Business": {
                    "career_goal": "Business Manager",
                    "summary": "Leadership skills and interest in business.",
                    "roadmap": [
                        "After 10th: Commerce or Science with Economics",
                        "After Intermediate: BBA/B.Com",
                        "After Degree: Industry experience, consider MBA",
                        "Job Opportunities: Business Analyst, Marketing Manager, Entrepreneur"
                    ]
                }
            }
            parsed_result = career_map.get(top_career, career_map["Technology"])

        record = {
            "user_id": ObjectId(session["user_id"]),
            "answers": answers,
            "career_goal": parsed_result.get("career_goal"),
            "summary": parsed_result.get("summary"),
            "roadmap": parsed_result.get("roadmap"),
            "timestamp": datetime.utcnow(),
            "ai_generated": AI_AVAILABLE
        }
        quiz_results.insert_one(record)
        progress_collection.update_one(
            {"user_id": ObjectId(session["user_id"])},
            {"$set": {"career_assessment_completed": True, "assessment_timestamp": datetime.utcnow()}},
            upsert=True
        )
        return jsonify({
            "career_goal": parsed_result.get("career_goal"),
            "summary": parsed_result.get("summary"),
            "roadmap": parsed_result.get("roadmap"),
            "saved": True,
            "ai_used": AI_AVAILABLE
        })
    except Exception as e:
        print("Quiz analysis error:", e)
        return jsonify({"error": "Failed to analyze quiz"}), 500

@app.route("/career_quiz_results")
def career_quiz_results():
    if "user_id" not in session:
        return redirect(url_for("login"))
    results = list(quiz_results.find({"user_id": ObjectId(session["user_id"])}).sort("timestamp", -1))
    for result in results:
        result["_id"] = str(result["_id"])
        result["user_id"] = str(result["user_id"])
        if isinstance(result["timestamp"], datetime):
            result["timestamp_str"] = result["timestamp"].strftime("%d %b %Y, %I:%M %p")
    return render_template("career_quiz_results.html", results=results)

# -------------------------
# Routes - Resume Builder
# -------------------------
@app.route("/resume")
def resume_builder_page():
    return render_template("resume_builder.html")

@app.route("/resume/generate", methods=["POST"])
def generate_resume():
    try:
        data = request.get_json(force=True)
        name = data.get("name", "").strip()
        email = data.get("email", "").strip()
        phone = data.get("phone", "").strip()
        education = data.get("education", "").strip()
        experience = data.get("experience", "").strip()
        skills = data.get("skills", "").strip()
        job_description = data.get("job_description", "").strip() if data.get("job_description") else None

        prompt = build_prompt(name, email, phone, education, experience, skills, job_description)

        parsed = {
            "name": name,
            "email": email,
            "phone": phone,
            "summary": "",
            "experience": [],
            "education": education or "",
            "skills": [s.strip() for s in skills.split(",") if s.strip()] if skills else []
        }

        text = None
        if AI_AVAILABLE and MODEL_NAME and genai:
            try:
                if hasattr(genai, "GenerativeModel"):
                    model = genai.GenerativeModel(MODEL_NAME)
                    response = model.generate_content(prompt)
                    text = getattr(response, "text", None) or getattr(response, "content", None)
                if not text and hasattr(genai, "TextGeneration"):
                    tg = getattr(genai, "TextGeneration")
                    create = getattr(tg, "create", None)
                    if callable(create):
                        resp = create(model=MODEL_NAME, prompt=prompt, max_output_tokens=512)
                        if isinstance(resp, dict):
                            if "candidates" in resp and resp["candidates"]:
                                text = resp["candidates"][0].get("content") or resp["candidates"][0].get("text")
                            elif "output" in resp and isinstance(resp["output"], list) and resp["output"]:
                                text = resp["output"][0].get("content") or resp["output"][0].get("text")
                        else:
                            text = getattr(resp, "text", None)
                if not text and hasattr(genai, "generate_text"):
                    resp = genai.generate_text(model=MODEL_NAME, input=prompt)
                    text = getattr(resp, "text", None)
                    if not text and isinstance(resp, dict) and "candidates" in resp and resp["candidates"]:
                        text = resp["candidates"][0].get("content") or resp["candidates"][0].get("text")
            except Exception as e:
                print("Gemini resume generation failed:", e)
                text = None

        if not text:
            summary = f"{name} - {education}. Skilled in {', '.join(parsed['skills'])}."
            exp_lines = [ln.strip() for ln in re.split(r'\n|-', experience) if ln.strip()]
            if not exp_lines and experience:
                exp_lines = [experience]
            parsed["summary"] = summary
            parsed["experience"] = exp_lines[:6]
            return jsonify({"success": True, "resume": parsed})

        section = None
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            upper = line.upper()
            if upper.startswith("SUMMARY:"):
                section = "summary"
                parsed["summary"] = line[len("SUMMARY:"):].strip()
            elif upper.startswith("EXPERIENCE:"):
                section = "experience"
            elif upper.startswith("EDUCATION:"):
                section = "education"
                parsed["education"] = line[len("EDUCATION:"):].strip()
            elif upper.startswith("SKILLS:"):
                section = "skills"
                parsed["skills"] = [s.strip() for s in line[len("SKILLS:"):].split(",") if s.strip()]
            elif section == "experience" and line.startswith("-"):
                parsed["experience"].append(line[1:].strip())
            elif section == "summary" and line:
                parsed["summary"] += " " + line

        if isinstance(parsed["experience"], str) and parsed["experience"]:
            parsed["experience"] = [parsed["experience"]]

        return jsonify({"success": True, "resume": parsed})
    except Exception as e:
        print("generate_resume error:", e)
        return jsonify({"success": False, "error": str(e)}), 500

@app.route("/resume/download_pdf", methods=["POST"])
def download_pdf():
    try:
        data = request.get_json(force=True)
        resume = data.get("resume")
        if not resume:
            return jsonify({"success": False, "error": "Missing 'resume'"}), 400

        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
        tmp_name = tmp.name
        tmp.close()

        c = canvas.Canvas(tmp_name, pagesize=A4)
        width, height = A4
        left_margin, y = 50, height - 60

        c.setFont("Helvetica-Bold", 22)
        c.setFillColor(colors.darkblue)
        c.drawString(left_margin, y, resume.get("name", ""))
        y -= 28
        c.setFont("Helvetica-Oblique", 12)
        c.setFillColor(colors.gray)
        c.drawString(left_margin, y, resume.get("title", "Professional"))
        y -= 20

        c.setFont("Helvetica", 10)
        c.setFillColor(colors.black)
        contact = f"{resume.get('email','')} | {resume.get('phone','')}"
        c.drawString(left_margin, y, contact)
        y -= 20

        def add_section(title, content_list, bullet=False, italic=False, bold=False):
            nonlocal y
            c.setFont("Helvetica-Bold", 14)
            c.setFillColor(colors.darkgreen)
            c.drawString(left_margin, y, title)
            y -= 16
            c.setStrokeColor(colors.gray)
            c.setLineWidth(0.5)
            c.line(left_margin, y, width - left_margin, y)
            y -= 12
            for item in content_list:
                lines = split_text_to_lines(item, 100)
                for line in lines:
                    c.setFont("Helvetica-Bold" if bold else "Helvetica-Oblique" if italic else "Helvetica", 11)
                    prefix = "• " if bullet else ""
                    c.drawString(left_margin + (20 if bullet else 0), y, prefix + line)
                    y -= 14
                    if y < 80:
                        c.showPage()
                        y = height - 60

        add_section("Professional Summary", [resume.get("summary", "")])

        experience_entries = []
        for exp in resume.get("experience", []):
            if isinstance(exp, dict):
                title = exp.get("title", "")
                company = exp.get("company", "")
                duration = exp.get("duration", "")
                desc = exp.get("description", "")
                entry = f"{title} ({company}, {duration})\n{desc}"
            else:
                entry = exp
            experience_entries.append(entry)
        add_section("Experience", experience_entries, bullet=True)

        add_section("Education", [resume.get("education", "")], italic=True)

        courses = resume.get("courses", [])
        if courses:
            add_section("Courses", courses, bullet=True, italic=True)

        skills = resume.get("skills", [])
        if skills:
            c.setFont("Helvetica-Bold", 14)
            c.setFillColor(colors.darkgreen)
            c.drawString(left_margin, y, "Skills")
            y -= 16
            c.setStrokeColor(colors.gray)
            c.setLineWidth(0.5)
            c.line(left_margin, y, width - left_margin, y)
            y -= 12
            col1_x = left_margin
            col2_x = width / 2 + 20
            col_y = y
            for i, skill in enumerate(skills):
                x = col1_x if i % 2 == 0 else col2_x
                c.setFont("Helvetica", 11)
                c.setFillColor(colors.black)
                c.drawString(x, col_y, f"• {skill}")
                if i % 2 != 0:
                    col_y -= 14
            y = col_y - 20

        languages = resume.get("languages", "")
        if languages:
            add_section("Languages", [languages])

        c.save()

        return send_file(tmp_name, as_attachment=True, download_name=f"{resume.get('name','resume')}.pdf")
    except Exception as e:
        print("download_pdf error:", e)
        return jsonify({"success": False, "error": str(e)}), 500

# -------------------------
# Routes - API Endpoints
# -------------------------
@app.route("/api/user/status", methods=["GET"])
def api_get_status():
    if "user" not in session:
        return jsonify({"error": "not_logged_in"}), 401
    user = users.find_one({"email": session["user"]})
    user = attach_profile_url(user)
    return jsonify({
        "current_status": user.get("current_status") or "",
        "profile_pic_url": user.get("profile_pic_url") or "",
        "username": user.get("username") or ""
    }), 200

@app.route("/api/user/status", methods=["POST"])
def api_set_status():
    if "user" not in session:
        return jsonify({"error": "not_logged_in"}), 401
    data = {}
    try:
        if request.is_json:
            data = request.get_json()
            new_status = data.get("current_status")
        else:
            new_status = request.form.get("current_status")
    except Exception:
        new_status = request.form.get("current_status") or None

    if not new_status:
        return jsonify({"error": "missing_status"}), 400

    user_id = session.get("user_id")
    try:
        users.update_one({"_id": ObjectId(user_id)}, {"$set": {"current_status": new_status}})
        progress_collection.update_one(
            {"user_id": ObjectId(user_id)},
            {"$set": {"profile_completed": True, "profile_timestamp": datetime.utcnow()}},
            upsert=True
        )
        return jsonify({"ok": True, "current_status": new_status}), 200
    except Exception as e:
        print("api_set_status error:", e)
        return jsonify({"error": "update_failed"}), 500
# -------------------------
# Run App
# -------------------------
if __name__ == "__main__":
    app.run(debug=True, port=int(os.environ.get("PORT", 5001)))