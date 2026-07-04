"""Scrape AI and LLM-related Reddit posts into structured JSON."""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import praw
from dotenv import load_dotenv
from praw.models import MoreComments
from prawcore.exceptions import RequestException, ResponseException, ServerError, TooManyRequests


DEFAULT_SUBREDDITS = ["MachineLearning", "LocalLLaMA", "artificial"]
DEFAULT_MIN_UPVOTES = 25
DEFAULT_POST_LIMIT = 25
DEFAULT_OUTPUT_DIR = "data"
TOP_COMMENT_LIMIT = 3

logger = logging.getLogger(__name__)


def configure_logging() -> None:
    """Configure console logging for command-line runs."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def parse_csv(value: str | None, default: list[str]) -> list[str]:
    """Parse comma-separated environment values into a clean list."""
    if not value:
        return default

    items = [item.strip() for item in value.split(",") if item.strip()]
    return items or default


def get_reddit_client() -> praw.Reddit:
    """Create an authenticated, read-only Reddit client from environment variables."""
    load_dotenv()

    client_id = os.getenv("REDDIT_CLIENT_ID")
    client_secret = os.getenv("REDDIT_CLIENT_SECRET")
    user_agent = os.getenv("REDDIT_USER_AGENT")

    missing = [
        name
        for name, value in {
            "REDDIT_CLIENT_ID": client_id,
            "REDDIT_CLIENT_SECRET": client_secret,
            "REDDIT_USER_AGENT": user_agent,
        }.items()
        if not value
    ]
    if missing:
        raise RuntimeError(
            "Missing Reddit API environment variables: "
            + ", ".join(missing)
            + ". Copy .env.example to .env and fill in your credentials."
        )

    return praw.Reddit(
        client_id=client_id,
        client_secret=client_secret,
        user_agent=user_agent,
        check_for_async=False,
    )


def get_top_comments(submission: Any, limit: int = TOP_COMMENT_LIMIT) -> list[dict[str, Any]]:
    """Return the highest-scored top-level comments for a submission."""
    try:
        submission.comments.replace_more(limit=0)
    except TooManyRequests as exc:
        retry_after = 60
        response = getattr(exc, "response", None)
        if response is not None:
            retry_after = int(response.headers.get("retry-after", retry_after))
        logger.warning("Rate limited while loading comments. Sleeping for %s seconds.", retry_after)
        time.sleep(retry_after)
        submission.comments.replace_more(limit=0)

    comments = [
        comment
        for comment in submission.comments
        if not isinstance(comment, MoreComments) and getattr(comment, "body", None)
    ]
    top_comments = sorted(comments, key=lambda comment: comment.score, reverse=True)[:limit]

    return [
        {
            "body": comment.body,
            "score": comment.score,
            "author": str(comment.author) if comment.author else None,
            "created_utc": datetime.fromtimestamp(comment.created_utc, tz=timezone.utc).isoformat(),
            "permalink": f"https://www.reddit.com{comment.permalink}",
        }
        for comment in top_comments
    ]


def fetch_subreddit_posts(
    reddit: praw.Reddit,
    subreddit_name: str,
    post_limit: int = DEFAULT_POST_LIMIT,
) -> list[dict[str, Any]]:
    """Fetch top posts from a subreddit for the last 24 hours."""
    logger.info("Fetching top posts from r/%s", subreddit_name)
    posts: list[dict[str, Any]] = []

    try:
        subreddit = reddit.subreddit(subreddit_name)
        for submission in subreddit.top(time_filter="day", limit=post_limit):
            posts.append(
                {
                    "title": submission.title,
                    "url": submission.url,
                    "subreddit": str(submission.subreddit),
                    "score": submission.score,
                    "num_comments": submission.num_comments,
                    "created_utc": datetime.fromtimestamp(
                        submission.created_utc,
                        tz=timezone.utc,
                    ).isoformat(),
                    "selftext": submission.selftext,
                    "permalink": f"https://www.reddit.com{submission.permalink}",
                    "top_comments": get_top_comments(submission),
                }
            )
    except TooManyRequests as exc:
        retry_after = 60
        response = getattr(exc, "response", None)
        if response is not None:
            retry_after = int(response.headers.get("retry-after", retry_after))
        logger.warning("Reddit rate limit reached for r/%s. Retry after %s seconds.", subreddit_name, retry_after)
    except (RequestException, ResponseException, ServerError) as exc:
        logger.error("Reddit API connection/server error for r/%s: %s", subreddit_name, exc)
    except Exception:
        logger.exception("Unexpected error while fetching r/%s", subreddit_name)

    return posts


def filter_posts(posts: list[dict[str, Any]], min_upvotes: int) -> list[dict[str, Any]]:
    """Filter posts by minimum Reddit score."""
    return [post for post in posts if post["score"] >= min_upvotes]


def save_to_json(posts: list[dict[str, Any]], output_dir: str | Path = DEFAULT_OUTPUT_DIR) -> Path:
    """Save scraped posts to a timestamped JSON file."""
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%M%S_utc")
    file_path = output_path / f"reddit_ai_content_{timestamp}.json"

    payload = {
        "scraped_at_utc": datetime.now(timezone.utc).isoformat(),
        "post_count": len(posts),
        "posts": posts,
    }
    file_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    logger.info("Saved %s posts to %s", len(posts), file_path)
    return file_path


def build_parser() -> argparse.ArgumentParser:
    """Build command-line arguments for local runs and automation."""
    parser = argparse.ArgumentParser(description="Scrape AI/LLM Reddit content into JSON.")
    parser.add_argument(
        "--subreddits",
        nargs="+",
        default=parse_csv(os.getenv("SUBREDDITS"), DEFAULT_SUBREDDITS),
        help="Subreddits to scrape without the r/ prefix.",
    )
    parser.add_argument(
        "--min-upvotes",
        type=int,
        default=int(os.getenv("MIN_UPVOTES", DEFAULT_MIN_UPVOTES)),
        help="Minimum score required for a post to be saved.",
    )
    parser.add_argument(
        "--post-limit",
        type=int,
        default=int(os.getenv("POST_LIMIT_PER_SUBREDDIT", DEFAULT_POST_LIMIT)),
        help="Maximum number of top posts to inspect per subreddit.",
    )
    parser.add_argument(
        "--output-dir",
        default=os.getenv("OUTPUT_DIR", DEFAULT_OUTPUT_DIR),
        help="Directory where JSON output files will be written.",
    )
    return parser


def main() -> int:
    """Run the Reddit scraper."""
    configure_logging()
    load_dotenv()
    args = build_parser().parse_args()

    try:
        reddit = get_reddit_client()
    except RuntimeError as exc:
        logger.error("%s", exc)
        return 1

    all_posts: list[dict[str, Any]] = []
    for subreddit_name in args.subreddits:
        all_posts.extend(fetch_subreddit_posts(reddit, subreddit_name, args.post_limit))

    filtered_posts = filter_posts(all_posts, args.min_upvotes)
    logger.info("Kept %s of %s posts with score >= %s", len(filtered_posts), len(all_posts), args.min_upvotes)
    save_to_json(filtered_posts, args.output_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
