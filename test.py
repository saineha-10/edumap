import google.generativeai as genai

genai.configure(api_key="AIzaSyCQv2qX_ATIyckgPOe8SjjDFbfZTd-Egq8")

models = genai.list_models()
for m in models:
    print(m.name, getattr(m, "description", ""))