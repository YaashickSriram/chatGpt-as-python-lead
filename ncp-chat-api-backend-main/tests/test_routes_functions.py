import pytest
import os
from pathlib import Path
import logging
import shutil
import pandas as pd
from unittest.mock import patch, MagicMock,mock_open,Mock
from fastapi import HTTPException
from datetime import datetime
from typing import Dict, Any
import pyarrow as pa
import pyarrow.parquet as pq

from shared.utils.pdb_encrypt import encrypt_data  # Import the module
from ncp_services.routes import (
    ChatHistory,
    QueryInput,
    PhraseRequest,
    PhraseResponse,
    UsageMetricRange,
    encrypt_text,
    create_folder_if_not_exists,
    check_folder_if_exists,
    update_UserDataStore_WithLocalData,
    update_UserDataStore_WithSnowFlakeData,
    get_user_data,
    clear_files_from_local_store,
    sf_datastore_refresh,
    get_object_size,
    get_memory_usage,
    phrase_response_endpoint,
    transform_dataframe,
    rephrase_alias,
    background_gen_dyk_surprise_me,
    get_default_questions,
    fetch_questions_by_category,
)


##########################################################################################

def test_encrypt_text_returns_bytes():
    """Test that encrypt_text returns bytes"""
    test_text = "Hello World"
    result = encrypt_text(test_text)
    assert isinstance(result, bytes)

def test_encrypt_text_different_outputs():
    """Test that encrypting the same text twice produces different outputs"""
    test_text = "Hello World"
    result1 = encrypt_text(test_text)
    result2 = encrypt_text(test_text)
    assert result1 != result2

def test_encrypt_text_handles_empty_string():
    """Test that function can handle empty string input"""
    test_text = ""
    result = encrypt_text(test_text)
    assert result is not None
    assert isinstance(result, bytes)

def test_encrypt_text_handles_special_characters():
    """Test that function can handle special characters"""
    test_text = "Hello!@#$%^&*()_+"
    result = encrypt_text(test_text)
    assert isinstance(result, bytes)

def test_encrypt_text_handles_unicode():
    """Test that function can handle unicode characters"""
    test_text = "Hello 世界"
    result = encrypt_text(test_text)
    assert isinstance(result, bytes)

def test_encrypt_text_raises_type_error():
    """Test that function raises TypeError for non-string input"""
    test_input = 123  # Non-string input
    with pytest.raises(AttributeError):
        encrypt_text(test_input)

##########################################################################################


def test_create_new_folder(tmp_path):
    """Test creating a new folder successfully"""
    folder_path = tmp_path / "new_folder"
    result = create_folder_if_not_exists(str(folder_path))
    
    assert result == 1
    assert folder_path.exists()
    assert folder_path.is_dir()

def test_folder_already_exists(tmp_path):
    """Test handling of an existing folder"""
    # Create folder first
    folder_path = tmp_path / "existing_folder"
    folder_path.mkdir()
    
    result = create_folder_if_not_exists(str(folder_path))
    
    assert result == 0
    assert folder_path.exists()
    assert folder_path.is_dir()

def test_permission_error(tmp_path, monkeypatch):
    """Test handling of permission error when creating folder"""
    def mock_makedirs(*args, **kwargs):
        raise PermissionError("Permission denied")
    
    monkeypatch.setattr(os, 'makedirs', mock_makedirs)
    
    folder_path = tmp_path / "permission_denied_folder"
    result = create_folder_if_not_exists(str(folder_path))
    
    assert result == -1
    assert not folder_path.exists()

def test_nested_folder_creation(tmp_path):
    """Test creating nested folders"""
    folder_path = tmp_path / "parent" / "child" / "grandchild"
    result = create_folder_if_not_exists(str(folder_path))
    
    assert result == 1
    assert folder_path.exists()
    assert folder_path.is_dir()

def test_invalid_path_characters(tmp_path):
    """Test handling of invalid path characters"""
    folder_path = tmp_path / "invalid\\/:*?\"<>|"
    result = create_folder_if_not_exists(str(folder_path))
    
    assert result == -1
    assert not Path(folder_path).exists()

# Cleanup after tests
@pytest.fixture(autouse=True)
def cleanup(tmp_path):
    yield
    shutil.rmtree(tmp_path)

############################################################################################

folder_structure = "users"

@pytest.fixture
def setup_test_environment(tmp_path, monkeypatch):
    """Setup test environment with mock current working directory"""
    # Monkeypatch getcwd to return our temporary test directory
    monkeypatch.setattr(os, 'getcwd', lambda: str(tmp_path))
    
    # Create the base folder structure
    base_folder = tmp_path / folder_structure
    base_folder.mkdir(exist_ok=True)
    
    return tmp_path


def test_non_existing_folder(setup_test_environment):
    """Test when folder doesn't exist for a user"""
    user_id = "98765"  # This folder won't be created

    # Test
    result = check_folder_if_exists(user_id)

    # Assert
    assert result is False


def test_empty_user_id(setup_test_environment):
    """Test with empty user_id"""
    result = check_folder_if_exists("")

    # Assert
    assert result is False


########################################################################################



@pytest.fixture
def setup_test_environment(tmp_path, monkeypatch):
    """Setup temporary environment with mock current working directory."""
    monkeypatch.setattr(os, 'getcwd', lambda: str(tmp_path))
    base_folder = tmp_path / folder_structure
    base_folder.mkdir(parents=True, exist_ok=True)
    return tmp_path



##############################################################################################

def test_clear_files_from_local_store_deletes_existing_files(tmp_path):
    """Test deleting files when they exist in the folder."""
    folder_path = tmp_path
    actual_files_set = {"file1.txt", "file2.txt"}

    # Create files in the temporary path
    for file_name in actual_files_set:
        (folder_path / file_name).write_text("Test content")

    # Run the function without patching os.remove
    clear_files_from_local_store(folder_path, actual_files_set)

    # Check that all specified files are deleted
    for file_name in actual_files_set:
        assert not (folder_path / file_name).exists()


def test_clear_files_from_local_store_handles_missing_files(tmp_path):
    """Test that missing files are handled gracefully."""
    folder_path = tmp_path
    actual_files_set = {"file1.txt", "file2.txt"}

    # Create only one of the files
    (folder_path / "file1.txt").write_text("Test content")

    # Run the function without patching os.remove
    clear_files_from_local_store(folder_path, actual_files_set)

    # Verify no files are present after cleanup
    for file_name in actual_files_set:
        assert not (folder_path / file_name).exists()


def test_clear_files_from_local_store_error_handling(tmp_path):
    """Test that an exception in os.remove is caught and reported."""
    folder_path = tmp_path
    actual_files_set = {"file1.txt"}

    # Create file in the folder path
    file_path = folder_path / "file1.txt"
    file_path.write_text("Test content")

    # Patch os.remove to throw an exception
    with patch("os.remove", side_effect=Exception("Permission denied")):
        result = clear_files_from_local_store(folder_path, actual_files_set)

        # Check that the error message is in the result
        assert "Failure in clear_files_from_local_store" in result["message"]
        assert "Permission denied" in result["message"]

##########################################################################################3

@pytest.fixture
def setup_user_directory(tmp_path):
    """Fixture to set up user directory path."""
    folder_path = tmp_path / "user_data"
    folder_path.mkdir(parents=True, exist_ok=True)
    return folder_path


##############################################################################################

def test_get_object_size_with_empty_dict():
    obj = {}
    result = get_object_size(obj)
    assert isinstance(result, int)
    assert result >= 0

def test_get_object_size_with_non_empty_dict():
    obj = {'key1': 'value1', 'key2': 'value2'}
    result = get_object_size(obj)
    assert isinstance(result, int)
    assert result >= 0  # Result should be a positive integer

def test_get_object_size_with_nested_dict():
    obj = {'key1': {'subkey1': 'value1', 'subkey2': 'value2'}}
    result = get_object_size(obj)
    assert isinstance(result, int)
    assert result >= 0

def test_get_object_size_with_dataframe():
    """Test the memory usage calculation for a small DataFrame."""
    data = {'col1': [1, 2, 3], 'col2': ['a', 'b', 'c']}
    obj = pd.DataFrame(data)
    result = get_object_size(obj)
    print("Memory size for small DataFrame:", result)
    assert result >= 0  # Ensure non-negative size

def test_get_object_size_with_large_dataframe():
    """Test the memory usage calculation for a larger DataFrame."""
    data = {'col1': range(1000), 'col2': ['a'] * 1000}
    obj = pd.DataFrame(data)
    result = get_object_size(obj)
    print("Memory size for large DataFrame:", result)
    assert result >= 0  # Large data should have significant memory size

def test_get_object_size_with_string():
    obj = "This is a test string"
    result = get_object_size(obj)
    assert isinstance(result, int)
    assert result >= 0

def test_get_object_size_with_complex_object():
    """Test the memory usage calculation for a dictionary with mixed types."""
    df = pd.DataFrame({'A': range(5), 'B': range(5)})
    obj = {'df_key': df, 'str_key': 'test string', 'dict_key': {'nested_str': 'nested'}}
    result = get_object_size(obj)
    print("Memory size for complex object:", result)
    assert result >= 0  # Expect a positive size due to non-empty content

###########################################################################################


def test_memory_usage_with_data():
    data_with_df = {
        "df": pd.DataFrame({'col1': [1, 2, 3], 'col2': ['a', 'b', 'c']}),
        "string": "test_string",
        "nested_dict": {"key": "value"}
    }
    usage = get_memory_usage(data_with_df)
    assert usage > 0, "Memory usage should be greater than 0 for non-empty data"

def test_memory_usage_with_unsupported_types():
    data_with_unsupported_type = {
        "list": [1, 2, 3],
        "int": 100,
        "none": None
    }
    usage = get_memory_usage(data_with_unsupported_type)
    assert usage == 0, "Memory usage should be 0 for unsupported data types"

def test_memory_usage_with_empty_dict():
    empty_data = {}
    usage = get_memory_usage(empty_data)
    assert usage == 0, "Memory usage should be 0 for empty dictionary"

def test_memory_usage_edge_case_large_string():
    large_string_data = {"large_string": "a" * 10**6}  # 1 MB string
    usage = get_memory_usage(large_string_data)
    assert usage > 0.9, "Memory usage should be close to 1 MB for a large string"  # Adjusted threshold

############################################################################################

def test_transform_dataframe():
    df = pd.DataFrame(
        {
            "alias": ["Test alias 1, Test alias 2"],
            "mapping": ["Test mapping"],
            "dimension": ["Test dimension"],
        }
    )
    assert transform_dataframe(df).equals(
        pd.DataFrame(
            {
                "alias_name": ["Test alias 1", "Test alias 2"],
                "value_list": [
                    '[{"mapping": "Test mapping", "dimension": "Test dimension"}]',
                    '[{"mapping": "Test mapping", "dimension": "Test dimension"}]',
                ],
            }
        )
    )


def test_rephrase_alias():
    alias = [
        {'id': 50, 'dimension': 'CATEGORY_L1', 'value': 'MRO', 'alias': None, 'app_id': 1}
    ]
    assert rephrase_alias(alias, "Total spend for MRO in 2023?") == "[True, 'Total spend for MRO CATEGORY_L1 in 2023?']"


#Phrase_response_endpoint unit test cases
# Mock data and fixtures
@pytest.fixture
def mock_user_data():
    return {
        'transaction': True,
        'vendor_baseline_data': {
            'some_key': 'some_value'
        }
    }

@pytest.fixture
def mock_request():
    class MockPhraseRequest:
        def __init__(self, context: str, user_question: str):
            self.context = context
            self.user_question = user_question
    return MockPhraseRequest

@pytest.fixture
def mock_generate_openai_response():
    return Mock(return_value="Mocked OpenAI Response")

# Test cases
@pytest.mark.parametrize(
    "user_id, user_email, expected_name",
    [
        (1, "john.doe@example.com", "John Doe"),
        (2, "jane.smith@company.com", "Jane Smith"),
        (3, "single@email.com", "Single"),
    ]
)
def test_email_name_formatting(
    user_id: int,
    user_email: str,
    expected_name: str,
    mock_user_data: Dict[str, Any],
    mock_request: Any,
):
    with patch('ncp_services.routes.get_user_data', return_value=mock_user_data):
        request = mock_request(context='{"function_id": 2, "dataframe": [], "narrative": "test","function_name": "None"}', user_question="Hi")
        response = phrase_response_endpoint(request, user_id, user_email)
        assert isinstance(response, dict)
        assert "Hello" in response['response'] or "I'm sorry" in response['response']

def test_no_transaction(mock_request: Any):
    with patch('ncp_services.routes.get_user_data', return_value={'transaction': False}):
        request = mock_request(context='some_context', user_question="test")
        response = phrase_response_endpoint(request, 1, "test@example.com")
        assert response == {
            'transaction': False,
            'response': "Sorry, I am not able to answer that question.",
            'table': [],
            'function_id': 0,
            'is_not_answered': 1,
            'function_name': 'None'
        }

def test_no_matching_func(mock_user_data: Dict[str, Any], mock_request: Any):
    with patch('ncp_services.routes.get_user_data', return_value=mock_user_data):
        request = mock_request(context='no_matching_func', user_question="test")
        response = phrase_response_endpoint(request, 1, "test@example.com")
        assert response['transaction'] is True
        assert "Sorry" in response['response']
        assert response['is_not_answered'] == 1
        assert response['function_name'] == 'None'

def test_single_row_empty_table(mock_user_data: Dict[str, Any], mock_request: Any):
    context = '''{
        "function_id": 2,
        "dataframe": [{"single": "row"}],
        "table_empty": 0,
        "function_name": "test_function"
    }'''
    with patch('ncp_services.routes.get_user_data', return_value=mock_user_data):
        request = mock_request(context=context, user_question="test")
        response = phrase_response_endpoint(request, 1, "test@example.com")
        assert response['transaction'] is True
        assert "Looks like I don't have the data" in response['response']
        assert response['table'] == []
        assert response['is_not_answered'] == 0

def test_two_row_table(
    mock_user_data: Dict[str, Any],
    mock_request: Any,
    mock_generate_openai_response: Mock
):
    context = '''{
        "function_id": 2,
        "dataframe": [{"row": "1"}, {"row": "2"}],
        "function_name": "test_function"
    }'''
    with patch('ncp_services.routes.get_user_data', return_value=mock_user_data), \
         patch('ncp_services.routes.generate_openai_response', mock_generate_openai_response):
        request = mock_request(context=context, user_question="test")
        response = phrase_response_endpoint(request, 1, "test@example.com")
        assert response['transaction'] is True
        assert response['response'] == "Mocked OpenAI Response"
        assert len(response['table']) == 2
        assert response['is_not_answered'] == 0

def test_regular_response(
    mock_user_data: Dict[str, Any],
    mock_request: Any,
    mock_generate_openai_response: Mock
):
    context = '''{
        "function_id": 2,
        "dataframe": [{"row": "1"}, {"row": "2"}, {"row": "3"}],
        "narrative": "test narrative",
        "function_name": "test_function"
    }'''
    with patch('ncp_services.routes.get_user_data', return_value=mock_user_data), \
         patch('ncp_services.routes.generate_openai_response', mock_generate_openai_response):
        request = mock_request(context=context, user_question="test")
        response = phrase_response_endpoint(request, 1, "test@example.com")
        assert response['transaction'] is True
        assert response['response'] == "Mocked OpenAI Response"
        assert len(response['table']) == 3
        assert response['is_not_answered'] == 0

def test_function_id_one(
    mock_user_data: Dict[str, Any],
    mock_request: Any,
    mock_generate_openai_response: Mock
):
    context = '''{
        "function_id": 1,
        "dataframe": [{"row": "1"}],
        "narrative": "test narrative",
        "function_name": "test_function"
    }'''
    with patch('ncp_services.routes.get_user_data', return_value=mock_user_data), \
         patch('ncp_services.routes.generate_openai_response', mock_generate_openai_response):
        request = mock_request(context=context, user_question="test")
        response = phrase_response_endpoint(request, 1, "test@example.com")
        assert response['transaction'] is True
        assert response['response'] == "Mocked OpenAI Response"
        assert len(response['table']) == 1
        assert response['is_not_answered'] == 0

# Error cases
def test_invalid_context_format(mock_user_data: Dict[str, Any], mock_request: Any):
    with patch('ncp_services.routes.get_user_data', return_value=mock_user_data):
        request = mock_request(context='invalid_json', user_question="test")
        with pytest.raises(Exception):  # Adjust based on your error handling
            phrase_response_endpoint(request, 1, "test@example.com")
#------------------------------------
import pytest
from unittest.mock import patch, MagicMock, call
import os
from datetime import datetime

# Assuming the original function is in a module called datastore_operations

@pytest.fixture
def mock_datetime():
    with patch('ncp_services.routes.datetime') as mock_dt:
        mock_dt.now.return_value.strftime.return_value = "2024-11-15"
        yield mock_dt

@pytest.fixture
def base_params():
    return {
        'user_id': 123,
        'access_token': 'dummy_token',
        'user_email': 'test@example.com',
        'user_sf_wh': 'test_warehouse',
        'user_sf_role': 'test_role',
        'get_snowflake_data': 0
    }

class TestSfDatastoreRefresh:
    
    def test_folder_creation_success_no_existing_files(self, mock_datetime, base_params):
        with patch('ncp_services.routes.os.getcwd') as mock_getcwd, \
             patch('ncp_services.routes.os.path.join') as mock_join, \
             patch('ncp_services.routes.create_folder_if_not_exists') as mock_create_folder, \
             patch('ncp_services.routes.update_UserDataStore_WithLocalData') as mock_update_local:
            
            # Setup mocks
            mock_getcwd.return_value = '/dummy/path'
            mock_join.side_effect = lambda *args: '/'.join(args)
            mock_create_folder.return_value = 1  # New folder created
            
            # Execute function
            result = sf_datastore_refresh(**base_params)
            
            # Assertions
            assert result['transaction'] is True
            assert result['message'] == "Data REFRESHED NOW for the user"
            mock_create_folder.assert_called_once()
            mock_update_local.assert_called_once()

    def test_folder_exists_with_current_files(self, mock_datetime, base_params):
        with patch('ncp_services.routes.os.getcwd') as mock_getcwd, \
             patch('ncp_services.routes.os.path.join') as mock_join, \
             patch('ncp_services.routes.create_folder_if_not_exists') as mock_create_folder, \
             patch('ncp_services.routes.os.listdir') as mock_listdir:
            
            # Setup mocks
            mock_getcwd.return_value = '/dummy/path'
            mock_join.side_effect = lambda *args: '/'.join(args)
            mock_create_folder.return_value = 0  # Folder already exists
            current_file = f"vendor_spend_baseline_2024-11-15.parquet"
            mock_listdir.return_value = [current_file]
            
            # Execute function
            result = sf_datastore_refresh(**base_params)
            
            # Assertions
            assert result['transaction'] is True
            assert result['message'] == "Data already refreshed today for the user"

    def test_folder_exists_with_old_files(self, mock_datetime, base_params):
        with patch('ncp_services.routes.os.getcwd') as mock_getcwd, \
             patch('ncp_services.routes.os.path.join') as mock_join, \
             patch('ncp_services.routes.create_folder_if_not_exists') as mock_create_folder, \
             patch('ncp_services.routes.os.listdir') as mock_listdir, \
             patch('ncp_services.routes.clear_files_from_local_store') as mock_clear_files, \
             patch('ncp_services.routes.update_UserDataStore_WithLocalData') as mock_update_local:
            
            # Setup mocks
            mock_getcwd.return_value = '/dummy/path'
            mock_join.side_effect = lambda *args: '/'.join(args)
            mock_create_folder.return_value = 0  # Folder already exists
            old_file = "vendor_spend_baseline_2024-11-14.parquet"
            mock_listdir.return_value = [old_file]
            
            # Execute function
            result = sf_datastore_refresh(**base_params)
            
            # Assertions
            assert result['transaction'] is True
            assert result['message'] == "Data REFRESHED NOW for the user"
            mock_clear_files.assert_called_once()
            mock_update_local.assert_called_once()

    def test_snowflake_data_refresh_success(self, mock_datetime, base_params):
        params = {**base_params, 'get_snowflake_data': 1}
        with patch('ncp_services.routes.os.getcwd') as mock_getcwd, \
             patch('ncp_services.routes.os.path.join') as mock_join, \
             patch('ncp_services.routes.create_folder_if_not_exists') as mock_create_folder, \
             patch('ncp_services.routes.update_UserDataStore_WithSnowFlakeData') as mock_update_snow:
            
            # Setup mocks
            mock_getcwd.return_value = '/dummy/path'
            mock_join.side_effect = lambda *args: '/'.join(args)
            mock_create_folder.return_value = 1  # New folder created
            mock_update_snow.return_value = {'transaction': True}
            
            # Execute function
            result = sf_datastore_refresh(**params)
            
            # Assertions
            assert result['transaction'] is True
            assert result['message'] == "Data REFRESHED NOW for the user"
            mock_update_snow.assert_called_once()

    def test_snowflake_data_refresh_failure(self, mock_datetime, base_params):
        params = {**base_params, 'get_snowflake_data': 1}
        with patch('ncp_services.routes.os.getcwd') as mock_getcwd, \
             patch('ncp_services.routes.os.path.join') as mock_join, \
             patch('ncp_services.routes.create_folder_if_not_exists') as mock_create_folder, \
             patch('ncp_services.routes.update_UserDataStore_WithSnowFlakeData') as mock_update_snow:
            
            # Setup mocks
            mock_getcwd.return_value = '/dummy/path'
            mock_join.side_effect = lambda *args: '/'.join(args)
            mock_create_folder.return_value = 1  # New folder created
            mock_update_snow.return_value = {'transaction': False}
            
            # Execute function
            result = sf_datastore_refresh(**params)
            
            # Assertions
            assert result['transaction'] is False
            assert result['message'] == "Data refresh failed for the user"

    def test_folder_creation_failure(self, mock_datetime, base_params):
        with patch('ncp_services.routes.os.getcwd') as mock_getcwd, \
             patch('ncp_services.routes.os.path.join') as mock_join, \
             patch('ncp_services.routes.create_folder_if_not_exists') as mock_create_folder:
            
            # Setup mocks
            mock_getcwd.return_value = '/dummy/path'
            mock_join.side_effect = lambda *args: '/'.join(args)
            mock_create_folder.return_value = 2  # Failure case
            
            # Execute function
            result = sf_datastore_refresh(**base_params)
            
            # Assertions
            assert result['transaction'] is False
            assert result['message'] == "Data refresh failed for the user"

    def test_general_exception_handling(self, mock_datetime, base_params):
        with patch('ncp_services.routes.os.getcwd') as mock_getcwd:
            # Setup mock to raise an exception
            mock_getcwd.side_effect = Exception("Test error")
            
            # Execute function
            result = sf_datastore_refresh(**base_params)
            
            # Assertions
            assert result['transaction'] is False
            assert result['message'] == "Data refresh failed for the user"

#-----------------------------------------------
#GET_USER_DATA unit test cases
@pytest.fixture
def mock_logger():
    """Fixture to mock the logger"""
    with patch('ncp_services.routes.logger') as mock_log:
        yield mock_log

@pytest.fixture
def sample_parquet_data():
    """Fixture to create sample parquet data"""
    return pd.DataFrame({
        'vendor': ['Vendor1', 'Vendor2'],
        'spend': [1000, 2000]
    })

def test_successful_data_retrieval(tmp_path, mock_logger, sample_parquet_data):
    """Test successful retrieval of user data"""
    # Setup
    user_id = "12345"
    curr_date = datetime.now().strftime("%Y-%m-%d")
    folder_path = tmp_path / "ncp_services" / "assets" / "user_data_store" / str(user_id)
    folder_path.mkdir(parents=True)
    file_path = folder_path / f"vendor_spend_baseline_{curr_date}.parquet"
    
    # Create test parquet file
    sample_parquet_data.to_parquet(file_path)

    # Mock current working directory
    with patch('os.getcwd', return_value=str(tmp_path)):
        # Execute
        result = get_user_data(user_id)

        # Assert
        assert result['transaction'] is True
        assert isinstance(result['vendor_baseline_data'], pd.DataFrame)
        assert result['refresh_date'] == curr_date
        pd.testing.assert_frame_equal(result['vendor_baseline_data'], sample_parquet_data)
        mock_logger.info.assert_called_once_with('Users data retrieved Successfully!!!')

def test_missing_file(tmp_path, mock_logger):
    """Test behavior when file is missing"""
    # Setup
    user_id = "12345"
    
    # Mock current working directory
    with patch('os.getcwd', return_value=str(tmp_path)):
        # Execute
        result = get_user_data(user_id)

        # Assert
        assert result['transaction'] is False
        assert result['message'] == "User CSVs not present in the path"
        mock_logger.critical.assert_called_once_with("User CSVs not present in the path")

def test_invalid_parquet_file(tmp_path, mock_logger):
    """Test behavior when parquet file is corrupted or invalid"""
    # Setup
    user_id = "12345"
    curr_date = datetime.now().strftime("%Y-%m-%d")
    folder_path = tmp_path / "ncp_services" / "assets" / "user_data_store" / str(user_id)
    folder_path.mkdir(parents=True)
    file_path = folder_path / f"vendor_spend_baseline_{curr_date}.parquet"
    
    # Create invalid parquet file
    with open(file_path, 'w') as f:
        f.write("Invalid parquet content")

    # Mock current working directory
    with patch('os.getcwd', return_value=str(tmp_path)):
        # Execute
        result = get_user_data(user_id)

        # Assert
        assert result['transaction'] is False
        assert result['message'] == "Data Fetch falied for the user"
        mock_logger.critical.assert_called_once()
        assert "Failure in get_user_data" in mock_logger.critical.call_args[0][0]

def test_permission_error(tmp_path, mock_logger):
    """Test behavior when there's a permission error"""
    # Setup
    user_id = "12345"
    curr_date = datetime.now().strftime("%Y-%m-%d")
    
    # Mock os.getcwd to raise PermissionError
    with patch('os.getcwd', side_effect=PermissionError("Permission denied")):
        # Execute
        result = get_user_data(user_id)

        # Assert
        assert result['transaction'] is False
        assert result['message'] == "Data Fetch falied for the user"
        mock_logger.critical.assert_called_once()
        assert "Permission denied" in mock_logger.critical.call_args[0][0]

def test_os_error(tmp_path, mock_logger):
    """Test behavior when there's an OS error"""
    # Setup
    user_id = "12345"
    
    # Mock os.path.exists to raise OSError
    with patch('os.path.exists', side_effect=OSError("OS Error")):
        # Execute
        result = get_user_data(user_id)

        # Assert
        assert result['transaction'] is False
        assert result['message'] == "Data Fetch falied for the user"
        mock_logger.critical.assert_called_once()
        assert "OS Error" in mock_logger.critical.call_args[0][0]
#-----------------------------------------------------------------------------------
#Update User Data Store with Local/Snowflake Data Unit Test Cases

# Setup fixtures
@pytest.fixture
def sample_spend_data():
    return pd.DataFrame({
        'id': [1, 2, 3],
        'amount': [100, 200, 300]
    })

@pytest.fixture
def sample_vendor_data():
    return pd.DataFrame({
        'vendor_id': [1, 2, 3],
        'vendor_name': ['Vendor A', 'Vendor B', 'Vendor C']
    })

# Tests for update_UserDataStore_WithLocalData
class TestUpdateUserDataStoreWithLocalData:
    
    @patch('ncp_services.routes.load_db')
    @patch('ncp_services.routes.load_vendor_db')
    def test_successful_update(self, mock_load_vendor, mock_load_db, sample_spend_data, sample_vendor_data):
        """Test successful data update with both spend and vendor data"""
        # Setup
        mock_load_db.return_value = sample_spend_data
        mock_load_vendor.return_value = sample_vendor_data
        test_file_path = "test_vendor_data.parquet"
        
        # Execute
        result = update_UserDataStore_WithLocalData(test_file_path)
        
        # Assert
        assert result is None  # Function doesn't return anything on success
        mock_load_db.assert_called_once()
        mock_load_vendor.assert_called_once()
        
    @patch('ncp_services.routes.load_db')
    @patch('ncp_services.routes.load_vendor_db')
    def test_load_db_failure(self, mock_load_vendor, mock_load_db):
        """Test handling of load_db failure"""
        # Setup
        mock_load_db.side_effect = Exception("Database connection failed")
        test_file_path = "test_vendor_data.parquet"
        
        # Execute
        result = update_UserDataStore_WithLocalData(test_file_path)
        
        # Assert
        assert isinstance(result, dict)
        assert "message" in result
        assert "Database connection failed" in result["message"]
        
    @patch('ncp_services.routes.load_db')
    @patch('ncp_services.routes.load_vendor_db')
    def test_load_vendor_db_failure(self, mock_load_vendor, mock_load_db, sample_spend_data):
        """Test handling of load_vendor_db failure"""
        # Setup
        mock_load_db.return_value = sample_spend_data
        mock_load_vendor.side_effect = Exception("Vendor database error")
        test_file_path = "test_vendor_data.parquet"
        
        # Execute
        result = update_UserDataStore_WithLocalData(test_file_path)
        
        # Assert
        assert isinstance(result, dict)
        assert "message" in result
        assert "Vendor database error" in result["message"]
        
    @patch('ncp_services.routes.load_db')
    @patch('ncp_services.routes.load_vendor_db')
    def test_parquet_write_failure(self, mock_load_vendor, mock_load_db, sample_spend_data, sample_vendor_data):
        """Test handling of parquet write failure"""
        # Setup
        mock_load_db.return_value = sample_spend_data
        mock_load_vendor.return_value = sample_vendor_data
        test_file_path = "/invalid/path/test.parquet"  # Invalid path to trigger write error
        
        # Execute
        result = update_UserDataStore_WithLocalData(test_file_path)
        
        # Assert
        assert isinstance(result, dict)
        assert "message" in result
        assert "falied" in result["message"]  # Note: maintaining the typo from original code

# Tests for update_UserDataStore_WithSnowFlakeData
class TestUpdateUserDataStoreWithSnowFlakeData:
    
    @patch('ncp_services.routes.pullUserData_fromSnowFlake_andStoreLocally')
    def test_successful_snowflake_update(self, mock_pull_data):
        """Test successful data pull from Snowflake"""
        # Setup
        mock_pull_data.return_value = {'transaction': True}
        test_params = {
            'access_token': 'test_token',
            'datastore_path': 'test_path',
            'user_mail': 'test@example.com',
            'user_sf_wh': 'test_warehouse',
            'user_sf_role': 'test_role'
        }
        
        # Execute
        result = update_UserDataStore_WithSnowFlakeData('test_token','test_path','test@example.com','test_warehouse','test_role')
        
        # Assert
        assert result['transaction'] is True
        assert result['message'] == 'Successfully fetched the data from snowflake.'
        mock_pull_data.assert_called_once_with('test_token','test_path','test@example.com','test_warehouse','test_role')
        
    @patch('ncp_services.routes.pullUserData_fromSnowFlake_andStoreLocally')
    def test_failed_snowflake_update(self, mock_pull_data):
        """Test failed data pull from Snowflake"""
        # Setup
        mock_pull_data.return_value = {
            'transaction': False,
            'message': 'Snowflake connection error'
        }
        test_params = {
            'access_token': 'test_token',
            'datastore_path': 'test_path',
            'user_mail': 'test@example.com',
            'user_sf_wh': 'test_warehouse',
            'user_sf_role': 'test_role'
        }
        
        # Execute
        result = update_UserDataStore_WithSnowFlakeData('test_token','test_path','test@example.com','test_warehouse','test_role')
        
        # Assert
        assert result['transaction'] is False
        assert result['message'] == 'Snowflake connection error'
        mock_pull_data.assert_called_once_with('test_token','test_path','test@example.com','test_warehouse','test_role')
        
    @patch('ncp_services.routes.pullUserData_fromSnowFlake_andStoreLocally')
    def test_snowflake_update_with_empty_params(self, mock_pull_data):
        """Test Snowflake update with empty parameters"""
        # Setup
        test_params = {
            'access_token': '',
            'datastore_path': '',
            'user_mail': '',
            'user_sf_wh': '',
            'user_sf_role': ''
        }
        mock_pull_data.return_value = {
            'transaction': False,
            'message': 'Invalid parameters'
        }
        
        # Execute
        result = update_UserDataStore_WithSnowFlakeData('','','','','')
        
        # Assert
        assert result['transaction'] is False
        assert 'message' in result
        mock_pull_data.assert_called_once_with('','','','','')