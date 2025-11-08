import re
from sklearn.feature_extraction.text import TfidfVectorizer

def extract_sections(text):
    sections = {
        'headline': text.split('\n')[0],
        'summary': re.search(r'Summary:(.*?)(Experience:|$)', text, re.DOTALL),
        'experience': re.findall(r'Experience:(.*)', text, re.DOTALL)
    }
    return sections

def analyze_profile(text):
    sections = extract_sections(text)
    vectorizer = TfidfVectorizer(stop_words='english')
    tfidf = vectorizer.fit_transform([text])
    keywords = vectorizer.get_feature_names_out()
    score = len(keywords)
    return {'sections': sections, 'keywords': keywords.tolist(), 'score': score}
