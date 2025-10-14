import os
import pytest
from unittest.mock import patch, MagicMock
from dotenv import load_dotenv, find_dotenv
from openai import OpenAI, AzureOpenAI
from shared.utils import api_service


class MockClient:
    class chat:
        class completions:
            @staticmethod
            def create(*args, **kwargs):
                return MagicMock(
                    choices=[MagicMock(message=MagicMock(content="Test content"))]
                )


# Mocking the environment variables


@pytest.fixture(scope="module", autouse=True)
def mock_env_vars():
    os.environ["OPENAI_API_VERSION"] = "v1"
    os.environ["OPENAI_API_BASE"] = "https://api.openai.com"
    os.environ["OPENAI_API_KEY"] = "test_key"


# Mocking the AzureOpenAI client


@pytest.fixture(scope="module", autouse=True)
def mock_client():
    with patch("shared.utils.api_service.AzureOpenAI", return_value=MockClient()) as _fixture:
        yield _fixture


# Testing the 'generate_openai_response' function


def test_generate_openai_response(mock_env_vars, mock_client):
    """
    Test the 'generate_openai_response' function with a sample prompt.
    """
    prompt = "Hello, how are you?"
    response = api_service.generate_openai_response(prompt)
    assert isinstance(response, str), "The response is not a string."


# Testing the 'generate_openai_response_4o' function


def test_generate_openai_response_4o(mock_env_vars, mock_client):
    """
    Test the 'generate_openai_response_4o' function with a sample prompt.
    """
    prompt = "Hello, how are you?"
    response = api_service.generate_openai_response_4o(prompt)
    assert isinstance(response, str), "The response is not a string."
