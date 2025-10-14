import pytest
from fastapi import HTTPException
from shared.utils.authenticate_user import get_current_user
from unittest.mock import patch, MagicMock
import time
import json

@patch("os.getenv")
@patch("base64.urlsafe_b64decode")
def test_get_current_user(mock_b64decode, mock_getenv):
    mock_getenv.side_effect = lambda var_name: "LOCAL" if var_name == "LOCAL_ENV_FLAG" else "expected-client-id"
    
    # Mock the payload part of the token with required fields
    now = int(time.time())
    mock_payload = json.dumps({
        "alg": "RS256",
        "exp": now + 3600,  # Expires in 1 hour
        "unique_name": "test@example.com",
        "name": "Test User",
        "appid": "expected-client-id"  # Mocked CLIENT_ID to match getenv
    }).encode("utf-8")

    # Mock base64 decoding to return the mocked payload
    mock_b64decode.side_effect = [b'{"alg": "RS256"}', mock_payload]

    token = "header.payload.signature"
    email, name = get_current_user(token, flag=1)

    
    # Assertions
    assert email == "test@example.com"
    assert name == "Test User"


@patch("os.getenv")
@patch("base64.urlsafe_b64decode")
def test_get_current_user_flag_None(mock_b64decode, mock_getenv):
    mock_getenv.side_effect = lambda var_name: "LOCAL" if var_name == "LOCAL_ENV_FLAG" else "expected-client-id"
    
    # Mock the payload part of the token with required fields
    now = int(time.time())
    mock_payload = json.dumps({
        "alg": "RS256",
        "exp": now + 3600,  # Expires in 1 hour
        "unique_name": "test@example.com",
        "name": "Test User",
        "appid": "expected-client-id"  # Mocked CLIENT_ID to match getenv
    }).encode("utf-8")

    # Mock base64 decoding to return the mocked payload
    mock_b64decode.side_effect = [b'{"alg": "RS256"}', mock_payload]

    token = "header.payload.signature"
    email = get_current_user(token, flag=None)
    # email1 = get_current_user(token)
    
    # Assertions
    assert email == "test@example.com"
    # assert email1 == "test@example.com"

@patch("os.getenv")
@patch("base64.urlsafe_b64decode")
def test_get_current_user_incorrect_alg(mock_b64decode, mock_getenv):
    mock_getenv.return_value = "LOCAL"
    
    # Mock an incorrect algorithm in the header
    mock_header = json.dumps({"alg": "HS256"}).encode("utf-8")
    mock_payload = json.dumps({"unique_name": "test@example.com", "name": "Test User"}).encode("utf-8")
    mock_b64decode.side_effect = [mock_header, mock_payload]
    
    token = "header.payload.signature"
    with pytest.raises(HTTPException) as excinfo:
        get_current_user(token)
    assert excinfo.value.detail == "Invalid Token or Un-Authenticated User"


@patch("os.getenv")
@patch("base64.urlsafe_b64decode")
def test_get_current_user_token_expired(mock_b64decode, mock_getenv):
    mock_getenv.return_value = "PROD"
    
    # Mock payload with an expired token
    expired_time = int(time.time()) - 3600  # Expired 1 hour ago
    mock_header = json.dumps({"alg": "RS256"}).encode("utf-8")
    mock_payload = json.dumps({
        "unique_name": "test@example.com",
        "name": "Test User",
        "exp": expired_time
    }).encode("utf-8")
    mock_b64decode.side_effect = [mock_header, mock_payload]
    
    token = "header.payload.signature"
    with pytest.raises(HTTPException) as excinfo:
        get_current_user(token)
    assert excinfo.value.detail == "Token has expired"


@patch("os.getenv")
@patch("base64.urlsafe_b64decode")
def test_get_current_user_no_unique_name(mock_b64decode, mock_getenv):
    mock_getenv.return_value = "LOCAL"
    
    # Mock payload without unique_name field
    mock_header = json.dumps({"alg": "RS256"}).encode("utf-8")
    mock_payload = json.dumps({
                    "name": "Test User",
                    "exp": int(time.time()) + 3600  # Add a future expiration time
                    }).encode("utf-8")
    mock_b64decode.side_effect = [mock_header, mock_payload]
    
    token = "header.payload.signature"
    with pytest.raises(HTTPException) as excinfo:
        get_current_user(token)
    assert excinfo.value.detail == "unique_name not available in access token"


@patch("os.getenv")
@patch("base64.urlsafe_b64decode")
def test_get_current_user_incorrect_client_id(mock_b64decode, mock_getenv):
    mock_getenv.side_effect = lambda var_name: "LOCAL" if var_name == "LOCAL_ENV_FLAG" else "expected-client-id"
    
    # Mock payload with a mismatched client ID
    mock_header = json.dumps({"alg": "RS256"}).encode("utf-8")
    mock_payload = json.dumps({
                        "unique_name": "test@example.com",
                        "name": "Test User",
                        "appid": "incorrect-client-id",
                        "exp": int(time.time()) + 3600  # Add a future expiration time
                    }).encode("utf-8")
    mock_b64decode.side_effect = [mock_header, mock_payload]
    
    token = "header.payload.signature"
    with pytest.raises(HTTPException) as excinfo:
        get_current_user(token)
    assert excinfo.value.detail == "Client-ID is incorrect"
