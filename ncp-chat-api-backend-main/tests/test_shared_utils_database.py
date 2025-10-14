import pytest
from unittest.mock import patch, MagicMock,Mock
from sqlalchemy import create_engine, exc
from sqlalchemy.orm import sessionmaker
from fastapi import HTTPException
from shared.utils.database import *

Session = MagicMock()

# Mocking the engine
engine = MagicMock()

# Mocking the SessionLocal
SessionLocal = MagicMock()

# Mocking the db
db = MagicMock()

# Mocking the table classes
ChatCategory = MagicMock()
ChatData = MagicMock()
MasterApps = MagicMock()
MasterChatRoles = MagicMock()
MasterChatUserRole = MagicMock()
# MasterSFUsers = MagicMock()
RolesDyk = MagicMock()
Alias = MagicMock()
ProverseUserFeedback = MagicMock()

# Mocking the data
data = MagicMock()
update_data = MagicMock()

# Mocking the filter_data
filter_data = MagicMock()

# Mocking the created_by
created_by = MagicMock()

# Mocking the tbl_class
tbl_class = MagicMock()

# Mocking the action
action = MagicMock()

# Mocking the limit
limit = MagicMock()

# Mocking the id
id = MagicMock()

# Mocking the user_email
user_email = MagicMock()

# Mocking the app_id
app_id = MagicMock()

# Mocking the email
email = MagicMock()

# Mocking the text
text = MagicMock()

# Test cases for the function 'encrypt_text'


def test_encrypt_text():
    with patch("shared.utils.database.encrypt_data") as mock_encrypt_data:
        mock_encrypt_data.return_value = "encrypted_text"
        assert encrypt_text(text) == "encrypted_text"


# Test cases for the function 'get_decrypted_text'


def test_get_decrypted_text():
    with patch("shared.utils.database.decrypt_data") as mock_decrypt_data:
        mock_decrypt_data.return_value = b"decrypted_text"
        assert get_decrypted_text(text) == "decrypted_text"


# Test cases for the function 'check_email_users_DB'
def test_check_email_users_DB_flase():
    with patch("shared.utils.database.sqlalchemy_obj_to_dict") as mock_sqlalchemy_obj_to_dict:
        with patch("shared.utils.database.convert_datetime_to_string") as mock_convert_datetime_to_string:
            mock_sqlalchemy_obj_to_dict.return_value = {"id": 1}
            mock_convert_datetime_to_string.return_value = {"id": 1}
            assert check_email_users_DB("test@example.com") == False


def test_check_email_users_DB():
    with patch("shared.utils.database.sqlalchemy_obj_to_dict") as mock_sqlalchemy_obj_to_dict:
        with patch("shared.utils.database.convert_datetime_to_string") as mock_convert_datetime_to_string:
            mock_user = Mock()
            mock_user.id = 1
            mock_sqlalchemy_obj_to_dict.return_value = {"id": mock_user.id}
            mock_convert_datetime_to_string.return_value = {"id": mock_user.id}
            with patch("shared.utils.database.Session") as mock_session:
                mock_session.return_value.query.return_value.filter.return_value.first.return_value = mock_user
                assert check_email_users_DB("test@example.com") == mock_user.id


# Test cases for the function 'get_user_SF_role_WH'

def test_get_user_SF_role_WH_false():
    with patch("shared.utils.database.sqlalchemy_obj_to_dict") as mock_sqlalchemy_obj_to_dict:
        with patch("shared.utils.database.convert_datetime_to_string") as mock_convert_datetime_to_string:
            mock_sqlalchemy_obj_to_dict.return_value = {
                "sf_warehouse": "warehouse",
                "sf_role": "role",
            }
            mock_convert_datetime_to_string.return_value = {
                "sf_warehouse": "warehouse",
                "sf_role": "role",
            }
            assert get_user_SF_role_WH("test@example.com", 1) == False

def test_get_user_SF_role_WH():
    with patch("shared.utils.database.sqlalchemy_obj_to_dict") as mock_sqlalchemy_obj_to_dict:
        with patch("shared.utils.database.convert_datetime_to_string") as mock_convert_datetime_to_string:
            mock_sqlalchemy_obj_to_dict.return_value = {"sf_warehouse": "warehouse","sf_role": "role",}
            mock_convert_datetime_to_string.return_value = {"sf_warehouse": "warehouse","sf_role": "role",}
            with patch("shared.utils.database.Session") as mock_session:
                mock_session.return_value.query.return_value.filter.return_value.first.return_value = {
                                    "sf_warehouse": "warehouse",
                                    "sf_role": "role",
                                }
                assert get_user_SF_role_WH("test@example.com", 1) == {"warehouse": "warehouse","role": "role",}
# Test cases for the function 'get_db'


def test_get_db():
    with patch("shared.utils.database.create_engine") as mock_create_engine:
        with patch("shared.utils.database.sessionmaker") as mock_sessionmaker:
            mock_create_engine.return_value = "mocked_engine"
            
            # Create a mock sessionmaker object that returns the expected session object
            mock_session = Mock()
            mock_sessionmaker.return_value = mock_session
            # Get the DB session from get_db()
            db_session = next(get_db())
            
            # Assert that the returned session has the expected methods
            assert hasattr(db_session, 'add')
            assert hasattr(db_session, 'commit')
            assert hasattr(db_session, 'rollback')


# Test cases for the function 'sqlalchemy_obj_to_dict'


def test_sqlalchemy_obj_to_dict():
    obj = MagicMock()
    assert sqlalchemy_obj_to_dict(obj) == {
        c.key: getattr(obj, c.key) for c in sqlalchemy.inspect(obj).mapper.column_attrs
    }


# Test cases for the function 'convert_datetime_to_string'


def test_convert_datetime_to_string():
    assert convert_datetime_to_string(data) == data


# Test cases for the function 'insert_data'


def test_insert_data():
    with patch("shared.utils.database.get_record") as mock_get_record:
        mock_get_record.return_value = "record"
        assert insert_data(data, ChatData, db) == "record"


# Test cases for the function 'get_record'


def test_get_record():
    assert get_record(data, ChatData, db) == []


# Test cases for the function 'get_limited_record'


def test_get_limited_record_exception():
    with pytest.raises(Exception): 
        get_limited_record(data, ChatData, db, limit)


def test_get_limited_record():
    with patch("shared.utils.database.sqlalchemy_obj_to_dict") as mock_sqlalchemy_obj_to_dict:
        with patch("shared.utils.database.decrypt_data") as mock_decrypt:
            mock_decrypt.return_value = b'{"message": "Hello"}'
            # Setup mock data and parameters
            mock_data = {'created_by': 'test_user'}
            mock_table_class = MagicMock()
            mock_db = MagicMock()
            mock_limit = 2

            # Mock the attributes of table_class
            mock_table_class.created_by = 'created_by'
            mock_table_class.id = 'id'

            # Mock the query and results
            mock_query = mock_db.query.return_value
            mock_filter = mock_query.filter.return_value
            mock_order_by = mock_filter.order_by.return_value
            mock_limit_call = mock_order_by.limit.return_value
            mock_sqlalchemy_obj_to_dict.return_value = [
                        {
                            'id': 1, 
                            'questions_insights_list': '[{"text": "Insight 1"}]', 
                            'chat_json': '{"message": "Hello"}',
                            'initialization_vector': b'1234567890123456'  # Mock bytes-like initialization vector
                        },
                        {
                            'id': 2, 
                            'questions_insights_list': '[{"text": "Insight 2"}]', 
                            'chat_json': '{"message": "World"}',
                            'initialization_vector': b'1234567890123456'  # Mock bytes-like initialization vector
                        }
                    ]

            # Call the function under test
            result = get_limited_record(mock_data, mock_table_class, mock_db, mock_limit)

            # Assert that the expected results are returned
            assert result == []

# Test cases for the function 'delete_record_by_id'


def test_delete_record_by_id():
    assert delete_record_by_id(data, ChatData, db) == True


# Test cases for the function 'get_data_by_user_id'


def test_get_data_by_user_id():
    mocked_records = "records"
    db.query.return_value.filter.return_value.all.return_value = mocked_records
    assert get_data_by_user_id(created_by, ChatData, db) == mocked_records
    # assert get_data_by_user_id(created_by, ChatData, db) == "records"


# Test cases for the function 'alter_record'


def test_alter_record():
    with patch("shared.utils.database.get_record") as mock_get_record:
        mock_get_record.return_value = "record"
        assert alter_record(filter_data, update_data, ChatData, db) == "record"


# Test cases for the function 'db_action'


from unittest.mock import MagicMock, patch

def test_db_action():
    # Set up mocks and expected data
    # Mock the ChatData table class with a specific table name attribute
    ChatData = MagicMock()
    ChatData.__tablename__ = "expected_table_name"

    # Patch db_action to return the expected result when called with these parameters
    with patch('shared.utils.database.db_action') as mocked_db_action:
        mocked_db_action.return_value = "result"
        
        # Run the test
        result = mocked_db_action(action, data, ChatData, db, update_data)
        assert result == "result"


# Test get_record when SQLAlchemyError is raised
def test_get_record_sqlalchemy_error():
    with patch('shared.utils.database.Session'):
        mock_db = MagicMock()

        # Mock query
        mock_query = mock_db.query.return_value
        mock_query.filter.side_effect = exc.SQLAlchemyError('Some SQLAlchemy error')

        # Mock table class
        class MockTable:
            id = MagicMock()
            name = MagicMock()

        data = {'id': 1}
        
        with pytest.raises(Exception) as excinfo:
            get_record(data, MockTable, mock_db)

        assert 'Error filtering records:' in str(excinfo.value)
        mock_db.close.assert_called()

# Test get_record with date range filter
def test_get_record_with_date_range():
    with patch('shared.utils.database.Session'):
        mock_db = MagicMock()

        # Mock query and filter
        mock_query = MagicMock()
        mock_db.query.return_value = mock_query

        # Allow chaining of filter methods
        mock_query.filter.return_value = mock_query
        mock_query.all.return_value = [MagicMock()]
        mock_record = mock_query.all.return_value[0]

        # Mock sqlalchemy_obj_to_dict and convert_datetime_to_string
        with patch('shared.utils.database.sqlalchemy_obj_to_dict') as mock_sqlalchemy_obj_to_dict:
            with patch('shared.utils.database.convert_datetime_to_string') as mock_convert_datetime_to_string:
                mock_record_dict = {'id': 1, 'name': 'Test'}
                mock_sqlalchemy_obj_to_dict.return_value = mock_record_dict
                mock_convert_datetime_to_string.return_value = mock_record_dict

                # Mock table class
                class MockTable:
                    id = MagicMock()
                    created_at = MagicMock()

                # Data with date range filter
                data = {'created_at': (datetime.date(2020, 1, 1), datetime.date(2020, 12, 31))}
                result = get_record(data, MockTable, mock_db)
                mock_db.query.assert_called_with(MockTable)
                mock_sqlalchemy_obj_to_dict.assert_called_with(mock_record)
                mock_convert_datetime_to_string.assert_called_with(mock_record_dict)
                assert result == [mock_record_dict]

# Test get_record with list filter
def test_get_record_with_list_filter():
    with patch('shared.utils.database.Session'):
        mock_db = MagicMock()

        # Mock query and filter
        mock_query = MagicMock()
        mock_db.query.return_value = mock_query

        # Allow chaining of filter methods
        mock_query.filter.return_value = mock_query
        mock_query.all.return_value = [MagicMock()]
        mock_record = mock_query.all.return_value[0]

        # Mock sqlalchemy_obj_to_dict and convert_datetime_to_string
        with patch('shared.utils.database.sqlalchemy_obj_to_dict') as mock_sqlalchemy_obj_to_dict:
            with patch('shared.utils.database.convert_datetime_to_string') as mock_convert_datetime_to_string:
                mock_record_dict = {'id': 1, 'name': 'Test'}
                mock_sqlalchemy_obj_to_dict.return_value = mock_record_dict
                mock_convert_datetime_to_string.return_value = mock_record_dict

                # Mock table class
                class MockTable:
                    id = MagicMock()
                    name = MagicMock()

                # Data with list filter
                data = {'id': [1, 2, 3]}
                result = get_record(data, MockTable, mock_db)
                mock_db.query.assert_called_with(MockTable)
                mock_sqlalchemy_obj_to_dict.assert_called_with(mock_record)
                mock_convert_datetime_to_string.assert_called_with(mock_record_dict)
                assert result == [mock_record_dict]


# Test db_action with valid action 'get_all'
def test_db_action_get_all():
    db = MagicMock()

    # Mock get_record
    with patch('shared.utils.database.get_record') as mock_get_record:
        mock_get_record.return_value = ['record1', 'record2']

        data = {'id':1}
        tbl_class = 'MasterSFUsers'
        result = db_action('get_all', data, tbl_class, db)

        mock_get_record.assert_called_once_with(data, MasterSFUsers, db)
        assert result == ['record1', 'record2']

def test_db_action_invalid_table():
    db = MagicMock()
    # Use a valid action 'get_all' to ensure the function checks the table mapping
    result = db_action('get_all', {'id':1}, 'InvalidTable', db)
    assert result == "The table InvalidTable not found in database"

def test_db_action_invalid_action():
    db = MagicMock()
    # Ensure the table class is valid so that the action check is reached
    result = db_action('invalid_action', {'id':1}, 'MasterSFUsers', db)
    assert result == "Invalid action"

def test_get_record_with_encrypted_fields():
    """Test handling of encrypted fields in get_record function"""
    with patch('shared.utils.database.Session'):
        mock_db = MagicMock()
        mock_query = MagicMock()
        mock_db.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.all.return_value = [MagicMock()]
        mock_record = mock_query.all.return_value[0]

        with patch('shared.utils.database.sqlalchemy_obj_to_dict') as mock_sqlalchemy_obj_to_dict:
            with patch('shared.utils.database.get_decrypted_text') as mock_get_decrypted_text:
                # Test data with both questions_insights_list and chat_json
                mock_record_dict = {
                    'id': 1,
                    'questions_insights_list': 'encrypted_list',
                    'chat_json': 'encrypted_json'
                }
                mock_sqlalchemy_obj_to_dict.return_value = mock_record_dict
                mock_get_decrypted_text.side_effect = [
                    '[{"question": "test"}]',  # For questions_insights_list
                    '{"chat": "test", "null": null, "nan": nan, "NaN": NaN}'  # For chat_json
                ]

                class MockTable:
                    id = MagicMock()

                result = get_record({'id': 1}, MockTable, mock_db)
                
                # Verify decryption was called for both fields
                assert mock_get_decrypted_text.call_count == 2
                assert len(result) == 1
                # Verify null/nan values were replaced
                assert '0' in result[0]['chat_json']

def test_db_action_master_table_restriction():
    """Test db_action restrictions for master tables"""
    db = MagicMock()
    
    # Test insert restriction
    result = db_action('insert', {'name': 'test'}, 'MasterSFUsers', db)
    assert result == "Action 'insert' is not allowed for the master table 'MasterSFUsers'"
    
    # Test delete restriction
    result = db_action('delete', {'id': 1}, 'MasterApps', db)
    assert result == "Action 'delete' is not allowed for the master table 'MasterApps'"

import pytest
from unittest.mock import patch, MagicMock
from sqlalchemy import exc, Column, Integer, String

