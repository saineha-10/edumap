from flask import Flask, render_template, request, jsonify
from utils.apify_scraper import extract_profile_text
from utils.enhancer import suggest_improvements

app = Flask(__name__)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/analyze', methods=['POST'])
def analyze():
    url = request.form['url']
    profile_text = extract_profile_text(url)

    if not profile_text:
        return jsonify({'error': 'Failed to extract profile content. Please check the URL or try again later.'}), 400

    suggestions = suggest_improvements(profile_text)
    return jsonify({'url': url, 'suggestions': suggestions})

if __name__ == '__main__':
    app.run(debug=True)
