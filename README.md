# Reddit AI Scraper

A Python scraper for collecting AI and LLM-related Reddit posts for a content curation pipeline. It currently pulls top posts from r/MachineLearning, r/LocalLLaMA, and r/artificial from the last 24 hours, then saves structured JSON for downstream email automation.

## Features

- Uses PRAW, the Python Reddit API Wrapper.
- Fetches top posts from configurable subreddits for the last 24 hours.
- Extracts title, URL, subreddit, score, comment count, creation timestamp, post body, permalink, and top 3 comments by upvotes.
- Filters posts by a configurable minimum upvote threshold.
- Saves timestamped JSON output in the `data/` folder.
- Loads credentials from `.env` with `python-dotenv`.
- Logs progress and handles Reddit API rate limits, server errors, and connection failures.
- Structured as a Python package so additional sources, such as X/Twitter, can be added later.

## Project Structure

```text
reddit-scraper/
├── data/                       # JSON output folder, ignored by git
├── src/
│   └── reddit_ai_scraper/
│       ├── __init__.py
│       ├── __main__.py
│       └── scraper.py
├── .env.example
├── .gitignore
├── pyproject.toml
├── README.md
└── requirements.txt
```

## Setup

### 1. Create a Reddit developer app

1. Log in to Reddit.
2. Go to <https://www.reddit.com/prefs/apps>.
3. Select **create another app**.
4. Choose **script** as the app type.
5. Add a name such as `reddit-ai-scraper`.
6. Set the redirect URI to `http://localhost:8080`.
7. Create the app.
8. Copy the client ID shown under the app name and the client secret.

### 2. Create and activate a virtual environment

```bash
python -m venv venv
```

Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

macOS/Linux:

```bash
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

Install this project in editable mode so the command-line module is available:

```bash
pip install -e .
```

### 4. Configure environment variables

Copy the example environment file:

```bash
cp .env.example .env
```

On Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Fill in `.env`:

```env
REDDIT_CLIENT_ID=your_client_id
REDDIT_CLIENT_SECRET=your_client_secret
REDDIT_USER_AGENT=reddit-ai-scraper by u/your_reddit_username

SUBREDDITS=MachineLearning,LocalLLaMA,artificial
MIN_UPVOTES=25
POST_LIMIT_PER_SUBREDDIT=25
OUTPUT_DIR=data
```

Do not commit `.env`. It is ignored by git.

## Usage

Run with the default configuration:

```bash
python -m reddit_ai_scraper
```

If you installed the package with `pip install -e .`, you can use:

```bash
reddit-ai-scraper
```

Override settings from the command line:

```bash
python -m reddit_ai_scraper --min-upvotes 50 --post-limit 10 --subreddits MachineLearning LocalLLaMA artificial
```

JSON output is written to `data/` with a name like:

```text
reddit_ai_content_2026-07-04_143022_utc.json
```

## JSON Output Shape

```json
{
  "scraped_at_utc": "2026-07-04T14:30:22+00:00",
  "post_count": 1,
  "posts": [
    {
      "title": "Example post",
      "url": "https://example.com",
      "subreddit": "MachineLearning",
      "score": 123,
      "num_comments": 45,
      "created_utc": "2026-07-04T12:00:00+00:00",
      "selftext": "Post body",
      "permalink": "https://www.reddit.com/r/MachineLearning/comments/example",
      "top_comments": [
        {
          "body": "Useful comment",
          "score": 20,
          "author": "reddit_user",
          "created_utc": "2026-07-04T12:30:00+00:00",
          "permalink": "https://www.reddit.com/r/MachineLearning/comments/example/comment"
        }
      ]
    }
  ]
}
```

## GitHub

This repository is intended to be published as `reddit-ai-scraper` under `nishanttyagi28`.

Before pushing, confirm that no credentials are present:

```bash
git status
git diff --cached
```
