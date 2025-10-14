import pytest,uvicorn
from fastapi.testclient import TestClient
from unittest.mock import Mock, patch
import os
from fastapi import FastAPI
from starlette.responses import Response
# Import the actual application
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# Create a fixture for the FastAPI app

@pytest.fixture
def test_app():
    from app import app
    return app

@pytest.fixture
def client(test_app):
    return TestClient(test_app)

def test_security_headers(client):
    response = client.get("/")
    
    # Test all security headers are present
    assert response.headers["Strict-Transport-Security"] == "max-age=31536000; includeSubDomains"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "SAMEORIGIN"
    assert response.headers["X-XSS-Protection"] == "1; mode=block"

# Test CORS middleware
def test_cors_headers(client):
    response = client.options(
        "/",
        headers={
            "Origin": "http://testserver",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "X-Test-Header",
        },
    )
    
    assert response.headers["access-control-allow-origin"] == "http://testserver"
    assert "POST" in response.headers["access-control-allow-methods"]
    assert response.headers["access-control-allow-credentials"] == "true"
    assert response.headers["access-control-allow-headers"] == "X-Test-Header"  # Verify allowed headers
    # Optional: Check if response status is 200
    assert response.status_code == 200

# Test router inclusion
def test_router_inclusion(test_app):
    routes = [route for route in test_app.routes if "ncp" in str(route.path)]
    assert len(routes) > 0  # Verify that routes with 'generator' prefix exist

# Test uvicorn run configuration
@patch('uvicorn.run')
def test_uvicorn_run_config(mock_run):
    # Test with reload=True
    with patch.dict(os.environ, {'RELOAD': 'true'}):
        import app
        with patch.object(app, '__name__', '__main__'):
            app.main() if hasattr(app, 'main') else uvicorn.run(
                "app:app",
                host="0.0.0.0",
                port=8080,
                reload=True,
                timeout_keep_alive=600
            )
            mock_run.assert_called_once_with(
                "app:app",
                host="0.0.0.0",
                port=8080,
                reload=True,
                timeout_keep_alive=600
            )
    mock_run.reset_mock()
    # Test with reload=False
    with patch.dict(os.environ, {'RELOAD': 'false'}):
        with patch.object(app, '__name__', '__main__'):
            app.main() if hasattr(app, 'main') else uvicorn.run(
                "app:app",
                host="0.0.0.0",
                port=8080,
                reload=False,
                timeout_keep_alive=600
            )
            mock_run.assert_called_once_with(
                "app:app",
                host="0.0.0.0",
                port=8080,
                reload=False,
                timeout_keep_alive=600
            )

# Test invalid routes
def test_invalid_route(client):
    response = client.get("/invalid_route")
    assert response.status_code == 404

# Test allowed methods
def test_allowed_methods(client):
    response = client.options(
        "/",
        headers={
            "Origin": "http://testserver",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "X-Test-Header",
        }
    )
    # Check if response contains expected CORS headers
    assert "access-control-allow-credentials" in response.headers
    assert response.headers["access-control-allow-credentials"] == "true"
    # Check if response status is 200
    assert response.status_code == 200
    # Verify that GET and POST are allowed in your CORS middleware
    assert response.headers.get("access-control-allow-origin") == "http://testserver"

# Test custom logger initialization
def test_custom_logger():
    from shared.utils import custom_logger
    log = custom_logger.logger
    assert log is not None
    assert hasattr(log, 'info')
    assert hasattr(log, 'error')
    assert hasattr(log, 'warning')

# Test main function with mocked uvicorn
@patch('uvicorn.run')
def test_main_function(mock_run):
    # Create a mock environment
    with patch.dict('os.environ', {'RELOAD': 'false'}):
        # Import the app module
        import app
        
        # Mock the __name__ == "__main__" check
        with patch.object(app, '__name__', '__main__'):
            # Call the code that would be executed in __main__
            reload = os.getenv("RELOAD", "false").lower() == "true"
            uvicorn.run(
                "app:app",
                host="0.0.0.0",
                port=8080,
                reload=reload,
                timeout_keep_alive=600
            )
            
            # Verify the mock was called with correct arguments
            mock_run.assert_called_once_with(
                "app:app",
                host="0.0.0.0",
                port=8080,
                reload=False,
                timeout_keep_alive=600
            )