"""
Minimal application Astronomy Picture of the Day
Based on Nasa APOD API
"""

import os
import re
import logging
from datetime import datetime
from html.parser import HTMLParser
import requests
from flask import Flask, render_template
from werkzeug.middleware.proxy_fix import ProxyFix

URL_ENDPOINT = "https://science.nasa.gov/wp-json/wp/v2/apod-basic"

logging.basicConfig(level=logging.INFO)

app = Flask(__name__)
# Apply ProxyFix to support running behind a reverse proxy
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)


class _TextExtractor(HTMLParser):
    """
    Collects the text content of an HTML fragment, dropping all tags
    """

    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def html_to_text(fragment):
    """
    Converts an HTML fragment to plain text with collapsed whitespace
    """
    parser = _TextExtractor()
    parser.feed(fragment or "")
    parser.close()
    return " ".join("".join(parser.parts).split())


def clean_explanation(fragment):
    """
    Keeps only the explanation itself: the API appends footer links after the first
    line break and repeats the "Explanation:" label (sometimes twice) already shown
    by the template
    """
    body = re.split(r"<br\b", fragment or "", maxsplit=1)[0]
    return re.sub(r"^(?:Explanation\s*:\s*)+", "", html_to_text(body))


@app.route("/")
def index():
    """
    Main route: fetches the Astronomy Picture of the Day from NASA API and renders the template
    """
    try:
        # The list is sorted newest first, so one item is today's picture
        result = requests.get(URL_ENDPOINT, params={"per_page": 1}, timeout=10)
        result.raise_for_status()
        content = result.json()[0]
        date = datetime.strptime(content["date"], "%Y-%m-%d")
        credit = content.get("copyright") or content.get("credit")
        return render_template(
            "index.html",
            date=date.strftime("%Y %B %d"),
            # "url" is the web page of the post; "hdurl" is the image itself
            image_url=content.get("hdurl"),
            image_title=html_to_text(content.get("title")),
            image_copyright=html_to_text(credit) or "Public domain",
            explanation=clean_explanation(content.get("explanation")),
            # For videos "hdurl" is only a still frame, so link to the post
            video_url=(
                content.get("permalink")
                if content.get("media_type") != "image"
                else None
            ),
        )
    except (requests.RequestException, ValueError, LookupError, TypeError) as e:
        logging.error("Error while calling NASA API: %r", e)
        return render_template(
            "index.html",
            date="N/A",
            image_url="",
            image_title="Retrieval error",
            image_copyright="N/A",
            explanation="Unable to fetch the picture of the day. Please try again later.",
        )


@app.route("/flask-healthz")
def health_check():
    """
    Health check endpoint
    """
    return "success"


if __name__ == "__main__":
    # Run the Flask app with configurable host, port, and debug mode
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 8000)),
        debug=bool(os.environ.get("DEBUG", False)),
    )
