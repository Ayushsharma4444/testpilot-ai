import os
from pathlib import Path
from urllib.parse import urlparse

import httpx
from dotenv import load_dotenv


# Load backend/.env
BACKEND_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BACKEND_DIR / ".env")


class FigmaAPIError(Exception):
    """Custom exception for Figma API errors."""


class FigmaClient:

    BASE_URL = "https://api.figma.com/v1"

    def __init__(self):

        self.token = os.getenv("FIGMA_ACCESS_TOKEN")

        if not self.token:
            raise FigmaAPIError(
                "FIGMA_ACCESS_TOKEN not found in backend/.env"
            )

    @staticmethod
    def extract_file_key(figma_url: str) -> str:

        parsed = urlparse(figma_url)

        if parsed.scheme not in ("http", "https"):
            raise ValueError("Invalid Figma URL scheme")

        hostname = (parsed.hostname or "").lower()

        if hostname != "figma.com" and not hostname.endswith(".figma.com"):
            raise ValueError("Please provide a valid Figma URL")

        parts = [part for part in parsed.path.split("/") if part]

        supported_types = {"design", "file", "proto", "board"}

        if len(parts) < 2 or parts[0] not in supported_types:
            raise ValueError("Could not extract Figma file key")

        return parts[1]

    async def get_file(
        self,
        figma_url: str,
        depth: int = 3
    ) -> dict:

        file_key = self.extract_file_key(figma_url)

        url = f"{self.BASE_URL}/files/{file_key}"

        headers = {
            "X-Figma-Token": self.token
        }

        params = {
            "depth": depth
        }

        async with httpx.AsyncClient(timeout=60.0) as client:

            response = await client.get(
                url,
                headers=headers,
                params=params
            )

        if response.status_code == 401:
            raise FigmaAPIError(
                "Invalid or expired Figma access token"
            )

        if response.status_code == 403:
            raise FigmaAPIError(
                "Access denied. Check file permissions and "
                "the file_content:read scope."
            )

        if response.status_code == 404:
            raise FigmaAPIError(
                "Figma file not found. Check the file URL."
            )

        if response.status_code == 429:
            raise FigmaAPIError(
                "Figma API rate limit reached. Try again later."
            )

        if response.is_error:
            raise FigmaAPIError(
                f"Figma API error {response.status_code}: "
                f"{response.text[:500]}"
            )

        data = response.json()

        if "document" not in data:
            raise FigmaAPIError(
                "Figma response does not contain document data"
            )

        return data