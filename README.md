# EduMap – AI-Powered Career Guidance Platform

EduMap is an AI-powered web application designed to help students make informed career and educational decisions through personalized assessments, career roadmaps, educational resources, and AI-assisted professional development tools.

## Features

- **Career Guidance:** Explore suitable career paths after 10th, 12th, Diploma, and Graduation.
- **AI-Powered Career Assessment:** Analyze student interests and provide personalized career recommendations using Gemini AI.
- **Personalized Dashboard:** Access career recommendations, educational information, and track user progress.
- **Educational News:** Fetch and categorize relevant educational news using NewsData.io and Gemini APIs.
- **AI Resume Builder:** Generate professional resumes based on user skills, education, and experience.
- **PDF Export:** Download generated resumes in PDF format using ReportLab.
- **Educational Resources:** Explore scholarships, competitive examinations, courses, and study materials.
- **User Authentication:** Session-based login and registration with bcrypt password hashing.
- **File Storage:** Store and retrieve profile images using MongoDB GridFS.

## Tech Stack

| Category | Technologies |
|---|---|
| Frontend | HTML, CSS, JavaScript |
| Backend | Python, Flask |
| Database | MongoDB |
| Artificial Intelligence | Google Gemini API |
| External API | NewsData.io |
| Authentication | Flask Sessions, bcrypt |
| File Storage | MongoDB GridFS |
| PDF Generation | ReportLab |

## System Architecture

```mermaid
flowchart TD
    A[User] --> B[Web Interface]
    B --> C[Flask Backend]
    C --> D[MongoDB]
    C --> E[Gemini API]
    C --> F[NewsData.io API]
    C --> G[ReportLab]
    D --> H[User Profiles and Career Assessments]
    E --> I[Career Recommendations and Resume Generation]
    F --> J[Educational News]
    G --> K[PDF Resume]
```

## How It Works

1. The user registers and logs into the platform.
2. The user selects their current educational level.
3. EduMap provides relevant career paths, courses, and educational resources.
4. The user completes a career assessment.
5. Gemini AI analyzes the assessment and generates personalized career recommendations.
6. User profiles, assessment results, and progress are stored in MongoDB.
7. Users can generate professional resumes and download them as PDF documents.

## Project Structure

```text
EduMap/
├── app.py
├── requirements.txt
├── static/
├── templates/
├── linkedin_enhancer/
│   ├── app.py
│   ├── ai/
│   ├── utils/
│   ├── static/
│   └── templates/
├── test.py
└── README.md
```

## Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/saineha-10/edumap.git
cd edumap
```

### 2. Create a Virtual Environment

```bash
python -m venv venv
```

Activate on Linux/macOS:

```bash
source venv/bin/activate
```

Activate on Windows:

```bash
venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
pip install google-generativeai
```

### 4. Configure Environment Variables

Create a `.env` file in the project root:

```env
MONGO_URI=your_mongodb_connection_string
GEMINI_API_KEY=your_gemini_api_key
SECRET_KEY=your_flask_secret_key
PORT=5001
```

Configure the educational news service with a valid NewsData.io API key.

Do not commit API keys or environment files to GitHub.

### 5. Run the Application

```bash
python app.py
```

Open the application in your browser:

http://localhost:5001

## Error Handling

- Keyword-based fallback for educational news classification.
- Duplicate detection for educational news articles.
- Input validation and password verification.
- Fallback handling for AI service failures.

## Future Enhancements

- AI-powered career counselling chatbot.
- Skill gap analysis and personalized learning recommendations.
- Internship and job recommendations.
- Multilingual career guidance.
- Advanced career progress analytics.
- Improved LinkedIn profile recommendations.

## Contributors

Developed as a collaborative student project to simplify career exploration and educational decision-making using artificial intelligence and full-stack web development.
