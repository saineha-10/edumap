import os
import requests
import time

APIFY_TOKEN = os.getenv("APIFY_API_TOKEN")
# Replace TASK_ID with the actual Apify task id (NOT actor id) you want to run.
# Example form: "username~task-name" or the numeric id shown in Apify console.
APIFY_TASK_ID = os.getenv("APIFY_TASK_ID")  # set this in your environment

RUN_ENDPOINT = "https://api.apify.com/v2/actor-tasks/{task_id}/run-sync-get-dataset-items?token={token}"

def extract_profile_text(linkedin_url, max_retries=2):
    if not APIFY_TOKEN or not APIFY_TASK_ID:
        print("Apify token or task id not configured (APIFY_API_TOKEN, APIFY_TASK_ID).")
        return None

    api_url = RUN_ENDPOINT.format(task_id=APIFY_TASK_ID, token=APIFY_TOKEN)
    payload = {"startUrls": [{"url": linkedin_url}]}
    headers = {"Content-Type": "application/json"}

    for attempt in range(1, max_retries + 1):
        try:
            resp = requests.post(api_url, json=payload, headers=headers, timeout=30)
            print(f"Apify request status: {resp.status_code}")
            try:
                j = resp.json()
            except Exception as e:
                print("Failed to decode JSON from Apify response:", e, "text:", resp.text[:1000])
                j = None

            if resp.status_code != 200:
                print("Apify returned non-200 status:", resp.status_code, "body:", resp.text[:1000])
                # retry on 5xx
                if 500 <= resp.status_code < 600 and attempt < max_retries:
                    time.sleep(1.5)
                    continue
                return None

            if not j or len(j) == 0:
                print("Apify returned empty dataset:", j)
                return None

            # The run-sync-get-dataset-items returns a list of items; take the first
            item = j[0]
            # adapt field names to what your Apify actor returns
            headline = item.get("headline", "") or item.get("title", "") or ""
            summary = item.get("summary", "") or item.get("about", "") or ""
            experience_list = item.get("experience", []) or item.get("workExperience", []) or []
            experience = []
            for exp in experience_list:
                title = exp.get("title", "") or exp.get("position", "")
                company = exp.get("companyName", "") or exp.get("company", "")
                period = exp.get("dateRange", "") or exp.get("period", "")
                line = " - ".join([p for p in [title, company, period] if p])
                if line:
                    experience.append(line)
            experience_text = "\n".join(experience)

            result = f"{headline}\n\nSummary: {summary}\n\nExperience:\n{experience_text}"
            return result

        except requests.exceptions.RequestException as e:
            print("Scraper error (requests exception):", e)
            if attempt < max_retries:
                time.sleep(1.0)
                continue
            return None

    return None
