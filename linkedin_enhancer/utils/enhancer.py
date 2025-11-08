from ai.gpt_rewriter import rewrite_section

def suggest_improvements(profile_text):
    lines = profile_text.splitlines()
    headline = lines[0]
    summary = ""
    for i, line in enumerate(lines):
        if line.strip().lower().startswith("summary:"):
            summary = line.replace("Summary:", "").strip()
            break

    improved_headline = rewrite_section(headline, "headline")
    improved_summary = rewrite_section(summary, "summary")

    return {
        'headline': improved_headline,
        'summary': improved_summary
    }
