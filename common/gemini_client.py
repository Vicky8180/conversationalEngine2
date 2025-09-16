# File: common/gemini_client.py
import google.generativeai as genai
import asyncio
from typing import Any, Optional, Dict
import os
from functools import lru_cache
import logging
from concurrent.futures import ThreadPoolExecutor

# Configure logging
logger = logging.getLogger(__name__)

# Global thread pool executor to reuse threads
_EXECUTOR = ThreadPoolExecutor(max_workers=10)

# Flag to track if API has been configured
_API_CONFIGURED = False

class AsyncGeminiClient:
    """Optimized asynchronous client for Google's Gemini API with caching and error handling"""

    def __init__(self, api_key: str, model_name: str = "models/gemini-1.5-flash"):
        """Initialize the Gemini client with API key and model name"""
        if not api_key:
            raise ValueError("API key cannot be empty")

        # Configure with the provided API key (only configure once globally)
        global _API_CONFIGURED
        if not _API_CONFIGURED:
            genai.configure(api_key=api_key)
            _API_CONFIGURED = True

        self.model = genai.GenerativeModel(model_name)
        self._response_cache = {}

    async def generate_content(self, prompt: str, **kwargs) -> Any:
        """
        Async wrapper around Gemini API with caching and error handling

        Args:
            prompt: The text prompt for content generation
            **kwargs: Additional parameters to pass to the Gemini API

        Returns:
            The generated content response
        """
        try:
            # Run synchronous API call in a separate thread to avoid blocking
            loop = asyncio.get_running_loop()
            response = await loop.run_in_executor(
                _EXECUTOR,
                lambda: self.model.generate_content(prompt, **kwargs)
            )
            return response

        except Exception as e:
            logger.error(f"Error generating content: {str(e)}")
            raise

    async def generate_content_stream(self, prompt: str, **kwargs) -> Any:
        """
        Stream responses from Gemini API for lower latency on longer responses

        Args:
            prompt: The text prompt for content generation
            **kwargs: Additional parameters to pass to the Gemini API

        Returns:
            A stream of generated content responses
        """
        try:
            loop = asyncio.get_running_loop()
            response_stream = await loop.run_in_executor(
                _EXECUTOR,
                lambda: self.model.generate_content(prompt, stream=True, **kwargs)
            )
            return response_stream

        except Exception as e:
            logger.error(f"Error generating content stream: {str(e)}")
            raise

@lru_cache(maxsize=1)
def get_gemini_client(model_name: str = "models/gemini-1.5-flash") -> AsyncGeminiClient:
    """
    Get or create a cached Gemini client instance

    Args:
        model_name: The model to use for generation

    Returns:
        An AsyncGeminiClient instance
    """
    api_key = os.environ.get("GEMINI_API_KEY")

    if not api_key:
        logger.warning("GEMINI_API_KEY not found in environment, using default key")
        api_key = "DEFAULT_API_KEY"

    try:
        return AsyncGeminiClient(api_key, model_name)
    except Exception as e:
        logger.error(f"Failed to create Gemini client: {str(e)}")
        raise
