import os
import pytest
import requests
import json
import re
from unittest.mock import patch
from shared.utils.common_utils import has_special_characters, get_powerbi_access_token


@pytest.mark.parametrize(
    "filename, format, expected",
    [
        ("test_file.txt", ".txt", False),
        ("test_file_with_special_chars@.txt", ".txt", True),
        ("test_file_without_format", ".txt", True),
    ],
)
def test_has_special_characters(filename, format, expected):
    """
    Test the function has_special_characters
    """
    assert has_special_characters(filename, format) == expected


@patch("requests.post")
def test_get_powerbi_access_token(mock_post):
    """
    Test the function get_powerbi_access_token
    """
    # Mocking the response from requests.post
    mock_response = mock_post.return_value
    mock_response.status_code = 200
    mock_response.json.return_value = {"access_token": "test_token"}

    # Test with successful response
    assert get_powerbi_access_token() == "test_token"

    # Test with unsuccessful response
    mock_response.status_code = 400
    assert get_powerbi_access_token() == False

    # Test with successful response but no access token
    mock_response.status_code = 200
    mock_response.json.return_value = {}
    assert get_powerbi_access_token() == False
