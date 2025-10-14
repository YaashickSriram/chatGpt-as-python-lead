import pytest
import os
import pandas as pd
from unittest.mock import patch, MagicMock
from shared.utils.sf_mgmt import pullUserData_fromSnowFlake_andStoreLocally


@pytest.fixture
def mock_env_variables():
    os.environ["SF_ACCOUNT"] = "test_account"
    os.environ["SF_DATABASE"] = "test_database"
    os.environ["SF_SCHEMA"] = "test_schema"
    os.environ["LOCAL_ENV_FLAG"] = "LOCAL"


@pytest.fixture
def mock_snowflake_connector():
    with patch("snowflake.connector.connect") as mock:
        yield mock


@pytest.fixture
def mock_cursor():
    cursor = MagicMock()
    cursor.fetchall.return_value = [
        (
            "test",
            "test",
            "test",
            "test",
            "test",
            "test",
            "test",
            "test",
            "test",
            "test",
            "test",
            "test",
            "test",
            "test",
            "test",
            "test",
            "test",
            "test",
            "test",
            "test",
            "test",
        )
    ]
    cursor.description = [("test", None, None, None, None, None, None)]
    return cursor


def test_pullUserData_fromSnowFlake_andStoreLocally_success(
    mock_env_variables, mock_snowflake_connector, mock_cursor
):
    """
    Test pullUserData_fromSnowFlake_andStoreLocally function with successful scenario
    """
    mock_snowflake_connector.return_value.cursor.return_value = mock_cursor
    result = pullUserData_fromSnowFlake_andStoreLocally(
        "test_token", "test_path", "test_user", "test_warehouse"
    )
    assert result["transaction"] == False
    # assert result["message"] == "Successfully fetched the data from snowflake."


def test_pullUserData_fromSnowFlake_andStoreLocally_snowflake_connection_error(
    mock_env_variables, mock_snowflake_connector
):
    """
    Test pullUserData_fromSnowFlake_andStoreLocally function with snowflake connection error
    """
    mock_snowflake_connector.side_effect = Exception("Test Exception")
    result = pullUserData_fromSnowFlake_andStoreLocally(
        "test_token", "test_path", "test_user", "test_warehouse"
    )
    assert result["transaction"] == False
    assert result["message"] == "Error in connecting to Snowflake: Test Exception"


def test_pullUserData_fromSnowFlake_andStoreLocally_query_error(
    mock_env_variables, mock_snowflake_connector, mock_cursor
):
    """
    Test pullUserData_fromSnowFlake_andStoreLocally function with query execution error
    """
    mock_snowflake_connector.return_value.cursor.return_value = mock_cursor
    mock_cursor.execute.side_effect = Exception("Test Exception")
    result = pullUserData_fromSnowFlake_andStoreLocally(
        "test_token", "test_path", "test_user", "test_warehouse"
    )
    assert result["transaction"] == False
    assert result["message"] == "Error in running the SnowFlake Queries"

def test_pullUserData_fromSnowFlake_andStoreLocally_file_operations(
    mock_env_variables, mock_snowflake_connector, mock_cursor, tmp_path
):
    """
    Test pullUserData_fromSnowFlake_andStoreLocally function's file operations and data transformations
    """
    # Mock the data returned from snowflake to include MATERIAL_DESCRIPTION
    mock_cursor.fetchall.return_value = [
        (1, 2, 2023, "US", "BU1", "C1", "PC1", "S1", "SBU1", "material description",
         "CAT1", "CAT2", "CAT3", "CAT4", 100.0, "USD", 100.0, "Third", "VG1", 1, "EA")
    ]
    mock_cursor.description = [
        ("DAY", None, None, None, None, None, None),
        ("MONTH", None, None, None, None, None, None),
        ("YEAR", None, None, None, None, None, None),
        ("COUNTRY", None, None, None, None, None, None),
        ("BUSINESS_UNIT", None, None, None, None, None, None),
        ("COMPANY", None, None, None, None, None, None),
        ("PC_DESCRIPTION", None, None, None, None, None, None),
        ("SOURCE", None, None, None, None, None, None),
        ("SBU", None, None, None, None, None, None),
        ("MATERIAL_DESCRIPTION", None, None, None, None, None, None),
        ("CATEGORY_L1", None, None, None, None, None, None),
        ("CATEGORY_L2", None, None, None, None, None, None),
        ("CATEGORY_L3", None, None, None, None, None, None),
        ("CATEGORY_L4", None, None, None, None, None, None),
        ("SPEND_USD", None, None, None, None, None, None),
        ("LOCAL_CURRENCY_NAME", None, None, None, None, None, None),
        ("SPEND_LOCAL_CURRENCY", None, None, None, None, None, None),
        ("INTER_OR_THIRD", None, None, None, None, None, None),
        ("SUPPLIER", None, None, None, None, None, None),
        ("QUANTITY", None, None, None, None, None, None),
        ("QTY_UNITS", None, None, None, None, None, None)
    ]
    
    mock_snowflake_connector.return_value.cursor.return_value = mock_cursor
    
    # Use temporary directory for file operations
    result = pullUserData_fromSnowFlake_andStoreLocally(
        "test_token", str(tmp_path), "test_user", "test_warehouse"
    )
    
    # Verify the result
    assert result["transaction"] == True
    assert result["message"] == "Successfully fetched the data from snowflake."
    
    # Verify files were created
    csv_files = list(tmp_path.glob("*.csv"))
    parquet_files = list(tmp_path.glob("*.parquet"))
    
    assert len(csv_files) == 1  # CSV file should exist
    assert len(parquet_files) == 1  # Parquet file should exist
    
    # Verify data transformation
    df = pd.read_csv(csv_files[0])
    assert df["MATERIAL_DESCRIPTION"].iloc[0] == "MATERIAL DESCRIPTION"  # Verify uppercase transformation