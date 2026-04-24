#!/usr/bin/env python3
"""Generate video using OpenRouter AI Video API with an input image."""

import os
import time
from datetime import datetime
from pathlib import Path
import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("OPENROUTER_API_KEY")
API_URL = os.getenv("OPENROUTER_API_URL", "https://openrouter.ai/api/v1")
MODEL = os.getenv("OPENROUTER_MODEL_VIDEOS", "bytedance/seedance-2.0")

HEADERS = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type": "application/json",
}


def submit_video_job(
    prompt: str,
    image_url: str | None = None,
    duration: int = 5,
    aspect_ratio: str = "16:9",
    resolution: str = "720p",
) -> dict:
    """Submit a video generation request."""
    payload = {
        "model": MODEL,
        "prompt": prompt,
        "duration": duration,
        "aspect_ratio": aspect_ratio,
        "resolution": resolution,
        "generate_audio": True,
    }

    if image_url:
        payload["input_references"] = [{"type": "image_url", "image_url": {"url": image_url}}]

    response = requests.post(f"{API_URL}/videos", headers=HEADERS, json=payload)
    if not response.ok:
        print(f"Error {response.status_code}: {response.text}")
    response.raise_for_status()
    return response.json()


def poll_for_completion(polling_url: str, timeout: int = 600, interval: int = 5) -> dict:
    """Poll until video is ready or timeout."""
    start = time.time()
    while time.time() - start < timeout:
        response = requests.get(polling_url, headers=HEADERS)
        response.raise_for_status()
        data = response.json()

        status = data.get("status")
        print(f"Status: {status}")

        if status == "completed":
            return data
        elif status in ("failed", "cancelled", "expired"):
            raise Exception(f"Video generation {status}: {data}")

        time.sleep(interval)

    raise TimeoutError(f"Video generation timed out after {timeout}s")


def download_video(video_url: str, output_dir: str = "results/videos") -> str:
    """Download video to local directory."""
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"video_{timestamp}.mp4"
    filepath = Path(output_dir) / filename

    print(f"Downloading video to {filepath}...")
    response = requests.get(video_url, headers=HEADERS, stream=True)
    response.raise_for_status()

    with open(filepath, "wb") as f:
        for chunk in response.iter_content(chunk_size=8192):
            f.write(chunk)

    print(f"Video saved: {filepath}")
    return str(filepath)


def generate_video(
    prompt: str,
    image_url: str | None = None,
    duration: int = 5,
    aspect_ratio: str = "16:9",
    resolution: str = "720p",
) -> str:
    """Generate a video and return the URL."""
    print(f"Submitting video job with model: {MODEL}")
    print(f"Prompt: {prompt}")
    if image_url:
        print(f"Input image: {image_url}")

    job = submit_video_job(prompt, image_url, duration, aspect_ratio, resolution)
    print(f"Job ID: {job.get('id')}")

    polling_url = job.get("polling_url")
    if not polling_url:
        polling_url = f"{API_URL}/videos/{job.get('id')}"

    print("Waiting for video generation...")
    result = poll_for_completion(polling_url)

    video_urls = result.get("unsigned_urls", [])
    if video_urls:
        print(f"\nVideo ready: {video_urls[0]}")
        local_path = download_video(video_urls[0])
        return local_path

    raise Exception("No video URL in response")


if __name__ == "__main__":
    # INPUT_IMAGE = "https://dyeranimalclinic.com/wp-content/uploads/2022/06/iStock-1361691537.jpg"
    # PROMPT = "A cat leaping from a bookshelf to a couch, looking at the camera with a friendly expression, soft natural lighting"

    INPUT_IMAGE = "https://assets.eflorist.com/site/EF-4504/assets/products/PZM_/skusku12780841.jpg"
    PROMPT = """You are a creative director and scriptwriter. Write a video advertisement script for the flower bouquet shown in this image. Include:

Scene-by-scene breakdown with visual descriptions (camera angles, lighting, setting)
Voiceover or dialogue for each scene
Background music suggestion (mood and genre)
On-screen text/captions that appear throughout
Call-to-action at the end (spoken and on-screen)
Hook in the first 3 seconds to stop the scroll

Tone: cinematic, emotional, and elegant. The video should make the viewer feel that gifting these flowers is a deeply meaningful gesture — not just a purchase.
Target platform: [Instagram Reel / YouTube Ad / TikTok — choose one]
Target audience: people shopping for gifts for loved ones (birthdays, anniversaries, sympathy, celebrations)

Name of the shop is Cook's Florist"""


    video_path = generate_video(
        prompt=PROMPT,
        image_url=INPUT_IMAGE,
        duration=5,
        aspect_ratio="16:9",
        resolution="720p",
    )
    print(f"\nVideo saved to: {video_path}")
