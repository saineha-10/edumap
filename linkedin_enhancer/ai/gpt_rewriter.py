import os
import google.generativeai as genai

genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
model = genai.GenerativeModel("gemini-pro")

def rewrite_section(section_text, section_type):
    prompt = f"Rewrite this LinkedIn {section_type} to be more impactful, keyword-rich, and recruiter-friendly:\n\n{section_text}"
    response = model.generate_content(prompt)
    return response.text
