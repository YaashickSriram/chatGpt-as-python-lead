from app import app
import pytest
from fastapi.testclient import TestClient
from dateutil.relativedelta import relativedelta
from fastapi import HTTPException
from ncp_services.routes import (
    router,
    ChatHistory,
    QueryInput,
    PhraseRequest,
    PhraseResponse,
    UsageMetricRange,
    UserFeedback,
    get_default_questions,
    fetch_questions_by_category
)
import random
from unittest.mock import patch, MagicMock
import os,json
import base64
from datetime import datetime, timedelta

client = TestClient(app)

# Create a test image file
image_path = os.path.join(os.getcwd(), "test_image.jpg")
with open(image_path, "wb") as f:
    f.write(os.urandom(1024))
with open(image_path, "rb") as f:
    test_image = base64.b64encode(f.read()).decode()

# Delete the test image file
os.remove(image_path)

@pytest.fixture(autouse=True)
def mock_env_vars(monkeypatch):
    monkeypatch.setenv("LOCAL_ENV_FLAG", "LOCAL")
    monkeypatch.setenv("ASTRO_AES_ENCRYPTION_KEY", "test_key")

# Add a fixture to mock the Azure Blob Storage client
@pytest.fixture(autouse=True)
def mock_blob_service_client(monkeypatch):
    mock_blob_service_client = MagicMock()
    monkeypatch.setattr(
        "ncp_services.routes.BlobServiceClient",
        lambda account_url: mock_blob_service_client,
    )

def test_retreive_user_data_not_found():
    with patch("ncp_services.routes.get_current_user") as mock_get_current_user:
        with patch("ncp_services.routes.check_email_users_DB") as mock_check_email_users_DB:
            with patch("ncp_services.routes.sf_datastore_refresh") as mock_sf_datastore_refresh:
                mock_get_current_user.return_value = "test_user"
                mock_check_email_users_DB.return_value = 1
                mock_sf_datastore_refresh.return_value = {
                    "transaction": True,
                    "message": "Data REFRESHED NOW for the user",
                }
                response = client.get(
                    "/ncp/retreive_user_data?get_snowflake_data=1",
                    headers={"Authorization": "Bearer test_token"},
                )
                assert response.status_code == 200
                assert response.json() == {
                    "transaction": False,
                    'status_code': 400,
                    "message": "User details not found in master_sf_users table.",
                }

def test_retreive_user_data_success():
    """Test successful data refresh scenario"""
    with patch("ncp_services.routes.get_current_user") as mock_get_current_user:
        with patch("ncp_services.routes.check_email_users_DB") as mock_check_email_users_DB:
            with patch("ncp_services.routes.sf_datastore_refresh") as mock_sf_datastore_refresh:
                with patch("ncp_services.routes.get_user_SF_role_WH") as mock_get_user_SF_role_WH:
                    # Set up mock responses in the correct order
                    test_email = "test_user@example.com"
                    test_token = "Bearer test_token"
                    test_id = 1
                    test_warehouse = "test_warehouse"
                    test_role = "test_role"
                    
                    # Mock return values
                    mock_get_current_user.return_value = test_email
                    mock_check_email_users_DB.return_value = test_id
                    mock_get_user_SF_role_WH.return_value = {
                        "warehouse": test_warehouse,
                        "role": test_role
                    }
                    mock_sf_datastore_refresh.return_value = {
                        "transaction": True,
                        "message": "Data REFRESHED NOW for the user"
                    }
                    
                    response = client.get(
                        "/ncp/retreive_user_data?get_snowflake_data=1",
                        headers={"Authorization": test_token},
                    )
                    
                    # Assert the mocks were called correctly
                    mock_get_current_user.assert_called_once()
                    mock_check_email_users_DB.assert_called_once_with(test_email)
                    mock_get_user_SF_role_WH.assert_called_once_with(test_email, app_id=1)
                    mock_sf_datastore_refresh.assert_called_once_with(
                        test_id,
                        "test_token",  # access_token without 'Bearer '
                        test_email,
                        test_warehouse,
                        test_role,
                        1  # get_snowflake_data
                    )
                    
                    # Assert the response is correct
                    assert response.status_code == 200
                    assert response.json() == {
                        "transaction": True,
                        "message": "Data REFRESHED NOW for the user"
                    }

def test_retreive_user_data_refresh_failed():
    """Test scenario where data refresh fails"""
    with patch("ncp_services.routes.get_current_user") as mock_get_current_user:
        with patch("ncp_services.routes.check_email_users_DB") as mock_check_email_users_DB:
            with patch("ncp_services.routes.sf_datastore_refresh") as mock_sf_datastore_refresh:
                with patch("ncp_services.routes.get_user_SF_role_WH") as mock_get_user_SF_role_WH:
                    # Mock responses for failed refresh
                    mock_get_current_user.return_value = "test_user"
                    mock_check_email_users_DB.return_value = 1
                    mock_get_user_SF_role_WH.return_value = True  # User exists in SF
                    mock_sf_datastore_refresh.return_value = {
                        "transaction": False,
                        "message": "Refresh failed",
                    }
                    
                    response = client.get(
                        "/ncp/retreive_user_data?get_snowflake_data=1",
                        headers={"Authorization": "Bearer test_token"},
                    )
                    
                    assert response.status_code == 200
                    assert response.json() == {
                        "transaction": False,
                        "status_code": 400,
                        "message": "Data refresh failed for the user"
                    }

def test_retreive_user_data_exception():
    """Test scenario where an exception occurs"""
    with patch("ncp_services.routes.get_current_user") as mock_get_current_user:
        with patch("ncp_services.routes.check_email_users_DB") as mock_check_email_users_DB:
            with patch("ncp_services.routes.sf_datastore_refresh") as mock_sf_datastore_refresh:
                with patch("ncp_services.routes.get_user_SF_role_WH") as mock_get_user_SF_role_WH:
                    # Mock to raise an exception
                    mock_get_current_user.return_value = "test_user"
                    mock_check_email_users_DB.side_effect = Exception("Test exception")
                    
                    response = client.get(
                        "/ncp/retreive_user_data?get_snowflake_data=1",
                        headers={"Authorization": "Bearer test_token"},
                    )
                    
                    assert response.status_code == 200
                    assert response.json() == {
                        "transaction": False,
                        "status_code": 400,
                        "message": "Data refresh failed for the user"
                    }

def test_send_query_no_chat_id():
    with patch("ncp_services.routes.get_current_user") as mock_get_current_user:
        with patch(
            "ncp_services.routes.check_email_users_DB"
        ) as mock_check_email_users_DB:
            with patch("ncp_services.routes.get_user_data") as mock_get_user_data:
                with patch(
                    "ncp_services.routes.generate_openai_response"
                ) as mock_generate_openai_response:
                    mock_get_current_user.return_value = "test_user"
                    mock_check_email_users_DB.return_value = 1
                    mock_get_user_data.return_value = {
                        "transaction": True,
                        "vendor_baseline_data": "test_data",
                        "refresh_date": "2022-01-01",
                    }
                    mock_generate_openai_response.return_value = "test_response"
                    response = client.post(
                        "/ncp/send_query",
                        json={
                            "user_question": "test_question",
                        },
                        headers={"Authorization": "Bearer test_token"},
                    )
                    assert response.status_code == 200
                    assert response.json() == {
                        'statusCode': 400, 'transaction': False,
                        'message': "Failed to fetch the data for the user: string indices must be integers, not 'str'"}

def test_send_query_with_exception():
    with patch("ncp_services.routes.get_current_user") as mock_get_current_user:
        with patch(
            "ncp_services.routes.check_email_users_DB"
        ) as mock_check_email_users_DB:
            with patch("ncp_services.routes.get_user_data") as mock_get_user_data:
                with patch(
                    "ncp_services.routes.generate_openai_response"
                ) as mock_generate_openai_response:
                    mock_get_current_user.return_value = "test_user"
                    mock_check_email_users_DB.return_value = 1
                    mock_get_user_data.return_value = {
                        "transaction": True,
                        "vendor_baseline_data": "test_data",
                        "refresh_date": "2022-01-01",
                    }
                    mock_generate_openai_response.side_effect = Exception(
                        "Test exception"
                    )
                    response = client.post(
                        "/ncp/send_query",
                        json={
                            "user_question": "test_question",
                        },
                        headers={"Authorization": "Bearer test_token"},
                    )
                    assert response.status_code == 200
                    assert response.json() == {
                        "statusCode": 400,
                        "transaction": False,
                        "message": "Failed to fetch the data for the user: string indices must be integers, not 'str'",
                    }

def test_send_query_with_chat_id():
    with patch("ncp_services.routes.get_current_user") as mock_get_current_user:
        with patch("ncp_services.routes.check_email_users_DB") as mock_check_email_users_DB:
            with patch("ncp_services.routes.get_user_data") as mock_get_user_data:
                with patch("ncp_services.routes.generate_openai_response") as mock_generate_openai_response:
                    with patch("ncp_services.routes.db_action") as mock_db_action:
                        mock_get_current_user.return_value = "test_user"
                        mock_check_email_users_DB.return_value = 1
                        mock_get_user_data.return_value = {
                            "transaction": True,
                            "vendor_baseline_data": "test_data",
                            "refresh_date": "2022-01-01",
                        }
                        mock_generate_openai_response.return_value = "test_response"
                        mock_db_action.return_value = [
                            {
                                "id": 1,
                                "chat_json": {
                                    "user_question": "test_question",
                                    "response": "test_response",
                                },
                            }
                        ]
                        response = client.post(
                            "/ncp/send_query",
                            json={
                                "user_question": "test_question",
                                "chat_id": "test_chat_id",
                            },
                            headers={"Authorization": "Bearer test_token"},
                        )
                        assert response.status_code == 200
                        assert response.json() == {
                        "statusCode": 400,
                        "transaction": False,
                        "message": "Failed to fetch the data for the user: string indices must be integers, not 'str'",
                    }

def test_is_liked_no_comment():
    with patch("ncp_services.routes.get_current_user") as mock_get_current_user:
        with patch(
            "ncp_services.routes.check_email_users_DB"
        ) as mock_check_email_users_DB:
            with patch("ncp_services.routes.db_action") as mock_db_action:
                mock_get_current_user.return_value = "test_user"
                mock_check_email_users_DB.return_value = 1
                mock_db_action.return_value = "test_response"
                response = client.post(
                    "/ncp/is_liked?db_id=1&like_dislike=1",
                    headers={"Authorization": "Bearer test_token"},
                )
                assert response.status_code == 200
                assert response.json() == {'transaction': True,'message': 'User impression stored to database successfully'}

def test_get_user_feedback_no_image():
    with patch("ncp_services.routes.get_current_user") as mock_get_current_user:
        with patch(
            "ncp_services.routes.check_email_users_DB"
        ) as mock_check_email_users_DB:
            with patch("ncp_services.routes.db_action") as mock_db_action:
                mock_get_current_user.return_value = "test_user"
                mock_check_email_users_DB.return_value = 1
                mock_db_action.return_value = "test_response"
                response = client.post(
                    "/ncp/proverse_user_feedback",
                    json={
                        "app_name": "probot",
                        "description": "test_description",
                    },
                    headers={"Authorization": "Bearer test_token"},
                )
                assert response.status_code == 400
                assert response.json() == {'detail': 'Error in get_user_feedback: 400: No image file provided.'}

def test_get_user_feedback_invalid_image():
    with patch("ncp_services.routes.get_current_user") as mock_get_current_user:
        with patch(
            "ncp_services.routes.check_email_users_DB"
        ) as mock_check_email_users_DB:
            with patch("ncp_services.routes.db_action") as mock_db_action:
                mock_get_current_user.return_value = "test_user"
                mock_check_email_users_DB.return_value = 1
                mock_db_action.return_value = "test_response"
                response = client.post(
                    "/ncp/proverse_user_feedback",
                    json={
                        "app_name": "probot",
                        "description": "test_description",
                        "image_file": "invalid_image",
                    },
                    headers={"Authorization": "Bearer test_token"},
                )
                assert response.status_code == 200
                assert response.json() == {'message': 'User feedback stored successfully'}

def test_get_user_feedback_valid_image():
    with patch("ncp_services.routes.get_current_user") as mock_get_current_user:
        with patch(
            "ncp_services.routes.check_email_users_DB"
        ) as mock_check_email_users_DB:
            with patch("ncp_services.routes.db_action") as mock_db_action:
                mock_get_current_user.return_value = "test_user"
                mock_check_email_users_DB.return_value = 1
                mock_db_action.return_value = "test_response"
                response = client.post(
                    "/ncp/proverse_user_feedback",
                    json={
                        "app_name": "probot",
                        "description": "test_description",
                        "image_file": test_image,
                    },
                    headers={"Authorization": "Bearer test_token"},
                )
                assert response.status_code == 200
                assert response.json() == {
                    "message": "User feedback stored successfully"
                }

def test_logout_user():
    with patch("ncp_services.routes.get_current_user") as mock_get_current_user:
        with patch("ncp_services.routes.check_email_users_DB") as mock_check_email_users_DB:
            with patch("ncp_services.routes.os.path.exists") as mock_path_exists:
                with patch("ncp_services.routes.os.listdir") as mock_listdir:
                    with patch("ncp_services.routes.clear_files_from_local_store") as mock_clear_files:
                        mock_get_current_user.return_value = "test_user"
                        mock_check_email_users_DB.return_value = 1
                        mock_path_exists.return_value = True
                        mock_listdir.return_value = ["test_file"]
                        mock_clear_files.return_value = None
                        response = client.get(
                            "/ncp/logout_user",
                            headers={"Authorization": "Bearer test_token"},
                        )
                        assert response.status_code == 200
                        assert response.json() == {
                            "message": "User data cleared successfully!!!!!!!!!!!!!"}
                        
@pytest.fixture
def mock_authorization():
    """Create a valid authorization token for testing"""
    return "Bearer test_token_123"

def test_usage_metrics_current_month(mock_authorization):
    """Test usage metrics for current month"""
    today = datetime.today().date()
    first_day_of_current_month = today.replace(day=1)

    # Prepare mock data with serializable dates
    mock_chat_data = [
        {
            "app_id": "app1",
            "created_by": "user1",
            "is_liked": True,
            "chat_comment": "Great response",
            "function_name": "test_function",
            "is_not_answered": False,
            "response_time": 0.5,
            "query_tokens": 10,
            "response_tokens": 20,
            "created_at": today.isoformat()  # Convert to string
        }
    ]

    # Patch the db_action to return mock data
    with patch('ncp_services.routes.db_action', return_value=mock_chat_data):
        # Prepare the input
        input_data = {
            "range": "Current Month"
        }

        # Make the request with explicit Authorization header
        response = client.post(
            "/ncp/usage_metrics", 
            json=input_data, 
            headers={"Authorization": mock_authorization}
        )

        # Assertions
        assert response.status_code == 200, f"Response content: {response.text}"
        response_data = response.json()
        assert len(response_data['data']) == 1
        assert response_data['data'][0]['app_id'] == 'app1'
        assert response_data['data'][0]['created_at'] == today.isoformat()

def test_usage_metrics_previous_month(mock_authorization):
    """Test usage metrics for previous month"""
    today = datetime.today().date()
    first_day_of_current_month = today.replace(day=1)
    last_day_of_previous_month = first_day_of_current_month - timedelta(days=1)
    first_day_of_previous_month = last_day_of_previous_month.replace(day=1)

    # Prepare mock data for previous month
    mock_chat_data = [
        {
            "app_id": "app2",
            "created_by": "user2",
            "is_liked": False,
            "chat_comment": "Needs improvement",
            "function_name": "another_function",
            "is_not_answered": True,
            "response_time": 1.5,
            "query_tokens": 15,
            "response_tokens": 25,
            "created_at": first_day_of_previous_month.isoformat()  # Convert to string
        }
    ]

    # Patch the db_action to return mock data
    with patch('ncp_services.routes.db_action', return_value=mock_chat_data):
        # Prepare the input
        input_data = {
            "range": "Previous Month"
        }

        # Make the request
        response = client.post(
            "/ncp/usage_metrics", 
            json=input_data, 
            headers={"Authorization": mock_authorization}
        )

        # Assertions
        assert response.status_code == 200, f"Response content: {response.text}"
        response_data = response.json()
        assert len(response_data['data']) == 1
        assert response_data['data'][0]['app_id'] == 'app2'
        previous_month_date = datetime.fromisoformat(response_data['data'][0]['created_at']).date()
        assert first_day_of_previous_month <= previous_month_date <= last_day_of_previous_month

def test_usage_metrics_previous_three_months(mock_authorization):
    """Test usage metrics for previous three months"""
    today = datetime.today().date()
    first_day_of_current_month = today.replace(day=1)
    last_day_of_previous_month = first_day_of_current_month - timedelta(days=1)
    first_day_of_previous_three_months = (first_day_of_current_month - relativedelta(months=3)).replace(day=1)

    # Prepare mock data for previous three months
    mock_chat_data = [
        {
            "app_id": "app3",
            "created_by": "user3",
            "is_liked": True,
            "chat_comment": "Excellent service",
            "function_name": "third_function",
            "is_not_answered": False,
            "response_time": 0.7,
            "query_tokens": 12,
            "response_tokens": 22,
            "created_at": first_day_of_previous_three_months.isoformat()  # Convert to string
        }
    ]

    # Patch the db_action to return mock data
    with patch('ncp_services.routes.db_action', return_value=mock_chat_data):
        # Prepare the input
        input_data = {
            "range": "Previous Three Months"
        }

        # Make the request
        response = client.post(
            "/ncp/usage_metrics", 
            json=input_data, 
            headers={"Authorization": mock_authorization}
        )

        # Assertions
        assert response.status_code == 200, f"Response content: {response.text}"
        response_data = response.json()
        assert len(response_data['data']) == 1
        assert response_data['data'][0]['app_id'] == 'app3'
        previous_months_date = datetime.fromisoformat(response_data['data'][0]['created_at']).date()
        assert first_day_of_previous_three_months <= previous_months_date <= last_day_of_previous_month

def test_usage_metrics_invalid_range(mock_authorization):
    """Test usage metrics with an invalid range"""
    # Prepare the input with an invalid range
    input_data = {
        "range": "Invalid Range"
    }
    # Make the request
    response = client.post(
        "/ncp/usage_metrics",
        json=input_data,
        headers={"Authorization": mock_authorization}
    )
    # Assertions
    assert response.status_code == 422, f"Response content: {response.text}"
    
    # Optional: Validate the error details
    error_response = response.json()
    assert error_response['detail'][0]['type'] == 'literal_error'
    assert 'Input should be' in error_response['detail'][0]['msg']

def test_usage_metrics_no_data(mock_authorization):
    """Test usage metrics when no data is found"""
    # Patch the db_action to return an empty list
    with patch('ncp_services.routes.db_action', return_value=[]):
        # Prepare the input
        input_data = {
            "range": "Current Month"
        }

        # Make the request
        response = client.post(
            "/ncp/usage_metrics", 
            json=input_data, 
            headers={"Authorization": mock_authorization}
        )

        # Assertions
        assert response.status_code == 200, f"Response content: {response.text}"
        response_data = response.json()
        assert len(response_data['data']) == 0

# Mock Authorization class to simulate credentials
class MockAuthorization:
    def __init__(self, credentials):
        self.credentials = credentials

def test_get_powerbi_token_successful():
    """
    Test successful retrieval of Power BI token
    """
    with patch('ncp_services.routes.get_current_user', return_value='test@example.com'), \
         patch('ncp_services.routes.check_email_users_DB', return_value='user_id'), \
         patch('ncp_services.routes.get_powerbi_access_token', return_value='mock_token'):
        
        # Create a mock authorization object
        mock_auth = MockAuthorization(credentials='valid_access_token')
        
        # Manually call the route function
        response = client.get("/ncp/get_powerbi_token", 
                              headers={"Authorization": "Bearer valid_access_token"})
        
        assert response.status_code == 200
        assert response.json() == {"token": "mock_token"}

def test_get_powerbi_token_generation_failure():
    """
    Test scenario where token generation fails
    """
    with patch('ncp_services.routes.get_current_user', return_value='test@example.com'), \
         patch('ncp_services.routes.check_email_users_DB', return_value='user_id'), \
         patch('ncp_services.routes.get_powerbi_access_token', return_value=None):

        response = client.get("/ncp/get_powerbi_token",
                              headers={"Authorization": "Bearer valid_access_token"})
        
        # Directly check the status code and detail
        assert response.status_code == 400
        assert "Error in geenrating get_powerbi_token" in response.json()['detail']

def test_get_powerbi_token_user_retrieval_failure():
    """
    Test scenario where user retrieval fails
    """
    with patch('ncp_services.routes.get_current_user', side_effect=Exception("User retrieval error")):

        response = client.get("/ncp/get_powerbi_token",
                              headers={"Authorization": "Bearer invalid_token"})
        
        # Directly check the status code and detail
        assert response.status_code == 400
        assert "Error in geenrating get_powerbi_token" in response.json()['detail']

def test_get_powerbi_token_email_check_failure():
    """
    Test scenario where email check in database fails
    """
    with patch('ncp_services.routes.get_current_user', return_value='test@example.com'), \
         patch('ncp_services.routes.check_email_users_DB', side_effect=Exception("DB check error")):

        response = client.get("/ncp/get_powerbi_token",
                              headers={"Authorization": "Bearer valid_access_token"})
        
        # Directly check the status code and detail
        assert response.status_code == 400
        assert "Error in geenrating get_powerbi_token" in response.json()['detail']

def test_init_gen_dyk_surprise_me_success(mock_authorization):
    test_email = "test@example.com"
    test_user_id = 123

    # Mock the dependencies
    with patch("ncp_services.routes.get_current_user") as mock_get_current_user:
        with patch("ncp_services.routes.check_email_users_DB") as mock_check_email_users_DB:
            # Set up mock returns
            mock_get_current_user.return_value = test_email
            mock_check_email_users_DB.return_value = test_user_id
            # Make the request
            response = client.get(
                "/ncp/init_gen_dyk_surprise_me",
                headers={"Authorization": mock_authorization},
            )

            # Assertions
            assert response.status_code == 200
            assert response.json() == {"Success": "Initiated background task"}
                
def test_init_gen_dyk_surprise_me_error(mock_authorization):
    test_token = "Bearer test_token"
    error_message = "Authentication failed"

    # Mock the dependencies
    with patch("ncp_services.routes.get_current_user") as mock_get_current_user:
        # Set up mock to raise an exception
        mock_get_current_user.side_effect = Exception(error_message)

        # Make the request
        response = client.get(
            "/ncp/init_gen_dyk_surprise_me",
            headers={"Authorization": mock_authorization},
        )

        # Assertions
        assert response.status_code == 400
        assert response.json() == {"detail": error_message}

def test_surprise_me_success(mock_authorization):
    test_email = "test@example.com"
    test_user_id = 123
    test_questions = ["What is ML?", "How does AI work?", "What is Data Science?"]
    mock_db_record = [{
        "questions_insights_list": {
            "questions": test_questions
        }
    }]
    
    with patch("ncp_services.routes.get_current_user") as mock_get_current_user:
        with patch("ncp_services.routes.check_email_users_DB") as mock_check_email_users_DB:
            with patch("ncp_services.routes.db_action") as mock_db_action:
                # Set up mock returns
                mock_get_current_user.return_value = test_email
                mock_check_email_users_DB.return_value = test_user_id
                mock_db_action.return_value = mock_db_record
                
                # Make the request
                response = client.get(
                    "/ncp/surprise_me",
                    headers={"Authorization": mock_authorization},
                )
                
                # Assertions
                assert response.status_code == 200
                response_data = response.json()
                assert "Question" in response_data
                assert response_data["Question"] in test_questions
                
def test_surprise_me_no_data(mock_authorization):
    test_email = "test@example.com"
    test_user_id = 123
    
    with patch("ncp_services.routes.get_current_user") as mock_get_current_user:
        with patch("ncp_services.routes.check_email_users_DB") as mock_check_email_users_DB:
            with patch("ncp_services.routes.db_action") as mock_db_action:
                # Set up mock returns
                mock_get_current_user.return_value = test_email
                mock_check_email_users_DB.return_value = test_user_id
                mock_db_action.return_value = []  # Empty record
                
                # Make the request
                response = client.get(
                    "/ncp/surprise_me",
                    headers={"Authorization": mock_authorization},
                )
                
                # Assertions
                assert response.status_code == 400
                assert response.json() == {'detail': '400: Data is not pulled yet from Snowflake.'}
                
def test_dyk_success(mock_authorization):
    test_email = "test@example.com"
    test_user_id = 123
    test_questions = ["What is ML?", "How does AI work?", "What is Data Science?"]
    mock_db_record = [{
        "questions_insights_list": {
            "insights": test_questions
        }
    }]
    
    with patch("ncp_services.routes.get_current_user") as mock_get_current_user:
        with patch("ncp_services.routes.check_email_users_DB") as mock_check_email_users_DB:
            with patch("ncp_services.routes.db_action") as mock_db_action:
                # Set up mock returns
                mock_get_current_user.return_value = test_email
                mock_check_email_users_DB.return_value = test_user_id
                mock_db_action.return_value = mock_db_record
                
                # Make the request
                response = client.get(
                    "/ncp/dyk",
                    headers={"Authorization": mock_authorization},
                )
                
                # Assertions
                assert response.status_code == 200
                response_data = response.json()
                assert "Insight" in response_data
                assert response_data["Insight"] in test_questions
                
def test_dyk_no_data(mock_authorization):
    test_email = "test@example.com"
    test_user_id = 123
    
    with patch("ncp_services.routes.get_current_user") as mock_get_current_user:
        with patch("ncp_services.routes.check_email_users_DB") as mock_check_email_users_DB:
            with patch("ncp_services.routes.db_action") as mock_db_action:
                # Set up mock returns
                mock_get_current_user.return_value = test_email
                mock_check_email_users_DB.return_value = test_user_id
                mock_db_action.return_value = []  # Empty record
                
                # Make the request
                response = client.get(
                    "/ncp/dyk",
                    headers={"Authorization": mock_authorization},
                )
                
                # Assertions
                assert response.status_code == 400
                assert response.json() == {'detail': '400: Data is not pulled yet from Snowflake.'}

def test_get_default_questions():
    # Test data
    test_category = 1
    test_app_id = 100
    mock_db = MagicMock()
    expected_questions = ["Default Q1", "Default Q2"]
    mock_record = [{"default_question": expected_questions}]
    
    with patch("ncp_services.routes.db_action") as mock_db_action:
        # Set up mock return
        mock_db_action.return_value = mock_record
        
        # Call function
        result = get_default_questions(test_category, test_app_id, mock_db)
        
        # Assertions
        assert result == expected_questions
        mock_db_action.assert_called_once_with(
            "get_all",
            {"id": test_category, "app_id": test_app_id},
            "ChatCategory",
            mock_db
        )

def test_fetch_questions_by_category_more_than_10_questions():
    # Test data
    test_category = 1
    test_app_id = 100
    test_user_id = 123
    mock_db = MagicMock()
    
    # Create mock records with more than 10 questions
    test_questions = [f"Question {i}" for i in range(15)]
    mock_records = [
        {"chat_json": {"user_question": q}} for q in test_questions
    ]
    
    with patch("ncp_services.routes.db_action") as mock_db_action:
        # Set up mock return
        mock_db_action.return_value = mock_records
        
        # Set random seed for predictable choice
        random.seed(42)
        
        # Call function
        result = fetch_questions_by_category(mock_db, test_category, test_app_id, test_user_id)
        
        # Assertions
        assert result in test_questions
        mock_db_action.assert_called_once_with(
            "get_limited_records",
            {
                "app_id": test_app_id,
                "chat_category_id": test_category,
                "created_by": test_user_id
            },
            "ChatData",
            mock_db
        )

def test_fetch_questions_by_category_less_than_10_questions():
    # Test data
    test_category = 1
    test_app_id = 100
    test_user_id = 123
    mock_db = MagicMock()
    
    # Create mock records with fewer than 10 questions
    test_questions = [f"Question {i}" for i in range(5)]
    mock_records = [
        {"chat_json": {"user_question": q}} for q in test_questions
    ]
    
    default_questions = ["Default Q1", "Default Q2"]
    mock_default_record = [{"default_question": default_questions}]
    
    with patch("ncp_services.routes.db_action") as mock_db_action:
        # Set up mock returns for both calls
        mock_db_action.side_effect = [mock_records, mock_default_record]
        
        # Call function
        result = fetch_questions_by_category(mock_db, test_category, test_app_id, test_user_id)
        
        # Assertions
        assert result == default_questions
        assert mock_db_action.call_count == 2
        
        # Verify both calls to db_action
        mock_db_action.assert_any_call(
            "get_limited_records",
            {
                "app_id": test_app_id,
                "chat_category_id": test_category,
                "created_by": test_user_id
            },
            "ChatData",
            mock_db
        )
        mock_db_action.assert_any_call(
            "get_all",
            {"id": test_category, "app_id": test_app_id},
            "ChatCategory",
            mock_db
        )

def test_fetch_questions_by_category_no_records():
    # Test data
    test_category = 1
    test_app_id = 100
    test_user_id = 123
    mock_db = MagicMock()
    
    default_questions = ["Default Q1", "Default Q2"]
    mock_default_record = [{"default_question": default_questions}]
    
    with patch("ncp_services.routes.db_action") as mock_db_action:
        # Set up mock returns for both calls
        mock_db_action.side_effect = [[], mock_default_record]
        
        # Call function
        result = fetch_questions_by_category(mock_db, test_category, test_app_id, test_user_id)
        
        # Assertions
        assert result == default_questions
        assert mock_db_action.call_count == 2
        
        # Verify both calls to db_action
        mock_db_action.assert_any_call(
            "get_limited_records",
            {
                "app_id": test_app_id,
                "chat_category_id": test_category,
                "created_by": test_user_id
            },
            "ChatData",
            mock_db
        )
        mock_db_action.assert_any_call(
            "get_all",
            {"id": test_category, "app_id": test_app_id},
            "ChatCategory",
            mock_db
        )

def test_fetch_questions_by_category_empty_questions():
    # Test data
    test_category = 1
    test_app_id = 100
    test_user_id = 123
    mock_db = MagicMock()
    
    # Create mock records with empty questions
    mock_records = [
        {"chat_json": {"user_question": ""}},
        {"chat_json": {"user_question": None}},
        {"chat_json": {}}
    ]
    
    default_questions = ["Default Q1", "Default Q2"]
    mock_default_record = [{"default_question": default_questions}]
    
    with patch("ncp_services.routes.db_action") as mock_db_action:
        # Set up mock returns for both calls
        mock_db_action.side_effect = [mock_records, mock_default_record]
        
        # Call function
        result = fetch_questions_by_category(mock_db, test_category, test_app_id, test_user_id)
        
        # Assertions
        assert result == default_questions
        assert mock_db_action.call_count == 2 

def test_suggest_questions_success(mock_authorization):
    test_email = "test@example.com"
    test_user_id = 123
    test_app_id = 1
    
    # Mock questions for each category
    mock_questions = [
        "Question for category 1",
        "Question for category 2",
        "Question for category 3"
    ]
    
    with patch("ncp_services.routes.get_current_user") as mock_get_current_user:
        with patch("ncp_services.routes.check_email_users_DB") as mock_check_email_users_DB:
            with patch("ncp_services.routes.fetch_questions_by_category") as mock_fetch_questions:
                # Set up mock returns
                mock_get_current_user.return_value = test_email
                mock_check_email_users_DB.return_value = test_user_id
                mock_fetch_questions.side_effect = mock_questions
                
                # Make the request
                response = client.get(
                    "/ncp/suggested_questions",
                    headers={"Authorization": mock_authorization},
                )
                
                # Assertions
                assert response.status_code == 200
                response_data = response.json()
                assert "suggested_questions" in response_data
                assert response_data["suggested_questions"] == mock_questions
                assert mock_fetch_questions.call_count == 3

def test_suggest_questions_error(mock_authorization):
    test_email = "test@example.com"
    error_message = "Failed to fetch questions"
    
    with patch("ncp_services.routes.get_current_user") as mock_get_current_user:
        with patch("ncp_services.routes.check_email_users_DB") as mock_check_email_users_DB:
            # Set up mock to raise an exception
            mock_get_current_user.return_value = test_email
            mock_check_email_users_DB.side_effect = Exception(error_message)
            
            # Make the request
            response = client.get(
                "/ncp/suggested_questions",
                headers={"Authorization": mock_authorization},
            )
            
            # Assertions
            assert response.status_code == 400
            assert response.json() == {"detail": error_message}
        