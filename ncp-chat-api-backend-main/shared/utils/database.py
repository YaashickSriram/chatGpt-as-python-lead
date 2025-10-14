from sqlalchemy import create_engine, func, Column, Integer, String, Text, TIMESTAMP, exc, CheckConstraint,JSON,Boolean, desc
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from fastapi import HTTPException
from sqlalchemy.orm import aliased
from sqlalchemy.dialects.postgresql import UUID
from shared.utils.key_vault import get_keyvault_secret
from shared.utils.pdb_encrypt import *
import os
import sqlalchemy
import datetime
# from azure.storage.blob import BlobServiceClient,upload_blob_to_url
import ast
import json
import logging
import re

# Get the DB-URL variables from Env-Vars (Note: This has to be replaced by Azure-Key vault)
env = os.getenv("LOCAL_ENV_FLAG")
if env in ("LOCAL", "DEV", "UAT", "PROD"):
    db_user = os.getenv("DB_USER")
    db_password = os.getenv("DB_PASSWORD")
    AES_SECRET_KEY = os.getenv("ASTRO_AES_ENCRYPTION_KEY")
else:
    db_user = get_keyvault_secret("PDB-USER")
    db_password = get_keyvault_secret("PDB-PASSWORD")
    AES_SECRET_KEY = get_keyvault_secret("ASTRO-AES-ENCRYPTION-KEY")
    
AES_SECRET_KEY = ast.literal_eval(AES_SECRET_KEY)
db_host = os.getenv("DB_HOST")
db_port = os.getenv("DB_PORT")
db_name = os.getenv("DB_NAME")
db_schema = os.getenv("DB_SCHEMA")

print("**************************************************")
print(f"db_schema: {db_schema}")
print("**************************************************")

BLOB_SAS_URL = os.getenv("SAS_URL")

# Build the DB-URL
DATABASE_URL = f"postgresql://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"

# Create engine once globally
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=1800,
    echo=True
)

# Reuse the sessionmaker
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
# Define the database (table) models
Base = declarative_base()
Base.metadata.create_all(engine)


class ChatCategory(Base):
    __tablename__ = 'chat_category'
    __table_args__ = {'schema': db_schema}
 
    id = Column(Integer, primary_key=True, server_default=f"nextval('{db_schema}.chat_category_id_seq'::regclass)")
    chat_category = Column(Text)
    created_by = Column(Integer)
    default_question = Column(Text)
    app_id = Column(Integer)

class MasterApps(Base):
    __tablename__ = 'master_apps'
    __table_args__ = {'schema': db_schema}

    id = Column(Integer, primary_key=True, server_default=f"nextval('{db_schema}.master_apps_id_seq'::regclass)")
    app_name = Column(String(250))
    created_at = Column(TIMESTAMP, server_default=func.current_timestamp())
    created_by = Column(Integer)
    updated_at = Column(TIMESTAMP, server_default=func.current_timestamp(), server_onupdate=func.current_timestamp())
    updated_by = Column(Integer)
    is_active = Column(Integer)
    deleted_at = Column(TIMESTAMP)
    deleted_by = Column(Integer)

class MasterP2Users(Base):
    __tablename__ = 'master_p2_users'
    __table_args__ = {'schema': db_schema}

    id = Column(Integer, primary_key=True, server_default=f"nextval('{db_schema}.master_p2_users_id_seq'::regclass)")
    name = Column(String(250))
    email = Column(String(250))
    team = Column(String(250))
    sf_role = Column(String(250))
    probot = Column(Integer)
    is_active = Column(Integer)

class ChatData(Base):
    __tablename__ = 'chat_data'
    __table_args__ = {'schema': db_schema}
 
    id = Column(Integer, primary_key=True, server_default=f"nextval('{db_schema}.chat_data_id_seq'::regclass)")
    app_id = Column(Integer)
    created_by = Column(Integer)
    chat_json = Column(Text)
    chat_thread_id = Column(Text)
    query_tokens = Column(Integer)
    response_tokens = Column(Integer)
    created_at = Column(TIMESTAMP, default=func.current_timestamp())
    updated_at = Column(TIMESTAMP, default=func.current_timestamp())
    updated_by = Column(Integer)
    is_active = Column(Integer)
    deleted_at = Column(TIMESTAMP)
    deleted_by = Column(Integer)
    is_liked = Column(Integer) # -1 dislike, 0 no-Action, 1 liked
    chat_comment = Column(String(250))
    function_name = Column(String(250))
    is_flag = Column(Integer)
    chat_category_id = Column(Integer)# 1 general_spend, 2 general_spend_by_grouping, 3 vendor_spend
    is_not_answered = Column(Integer)# 0 answered, 1 unanswered
    response_time = Column(Integer)

class RolesDyk(Base):
    __tablename__ = 'roles_dyk'
    __table_args__ = {'schema': db_schema}

    id = Column(Integer, primary_key=True, server_default=f"nextval('{db_schema}.roles_dyk_id_seq'::regclass)")
    role_id = Column(Integer)
    questions_insights_list = Column(Text)
    created_at = Column(TIMESTAMP, server_default=func.current_timestamp())
    created_by = Column(Integer)
    updated_at = Column(TIMESTAMP, server_default=func.current_timestamp(), server_onupdate=func.current_timestamp())
    updated_by = Column(Integer)
    is_active = Column(Integer)
    deleted_at = Column(TIMESTAMP)
    deleted_by = Column(Integer)

class Alias(Base):
    __tablename__ = 'alias'
    __table_args__ = {'schema': db_schema}
    
    id = Column(Integer, primary_key=True, server_default=f"nextval('{db_schema}.alias_id_seq'::regclass)")
    dimension = Column(Text)
    value = Column(Text)
    alias = Column(Text)
    app_id = Column(Integer)

class ProverseUserFeedback(Base):
    __tablename__ = 'proverse_user_feedback'
    __table_args__ = {'schema': db_schema}

    id = Column(Integer, primary_key=True, server_default=f"nextval('{db_schema}.proverse_user_feedback_id_seq'::regclass)")
    app_id = Column(Integer)
    description = Column(Text)
    image_path = Column(String(200))
    created_at = Column(TIMESTAMP, server_default=func.current_timestamp())
    created_by = Column(Integer)
    updated_at = Column(TIMESTAMP, server_default=func.current_timestamp(), server_onupdate=func.current_timestamp())
    updated_by = Column(Integer)
    is_active = Column(Integer)


#***************************Helper Functions for AES*************************
def encrypt_text(text):
    encrypted_data = encrypt_data(AES_SECRET_KEY, text.encode('utf-8'))
    return(encrypted_data)

def get_decrypted_text(text):
    decrypted_bytes = decrypt_data(AES_SECRET_KEY, text)
    result = decrypted_bytes.decode()
    return(result)

def check_email_users_DB(email,Session):
    UserNotFoundException = HTTPException(status_code=401, detail="Could not validate credentials")
    user = Session.query(MasterP2Users).filter(MasterP2Users.email == email,
                                               MasterP2Users.probot.in_([1, 2]),
                                               MasterP2Users.is_active == 1).first()
    if user:
        # print(user)
        result = sqlalchemy_obj_to_dict(user)
        result = convert_datetime_to_string(result)
        # print(result)
        return result['id']
    else:
        # raise UserNotFoundException
        return False

def get_user_SF_role_WH(user_email,Session):
    """This function should essentially get the Snow-Flake role stored in the 
    Astro database (PostgreSQL) against the given user_email. This table 'user_sf_role'
    should be a non-static table and should be dynamically updated once in a month or so.
    """
    UserNotFoundException = HTTPException(status_code=401, detail="Could not validate credentials")
    user = Session.query(MasterP2Users).filter(MasterP2Users.email == user_email,
                                               MasterP2Users.is_active == 1).first()
    if user:
        # print(user)
        result = sqlalchemy_obj_to_dict(user)
        result = convert_datetime_to_string(result)
        # print(result)
        return {"role": result['sf_role']}
    else:
        # raise UserNotFoundException
        return False

# *************************************CRUD functions*************************************
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def sqlalchemy_obj_to_dict(obj):
    """
    Convert an SQLAlchemy object to a dictionary.
    """
    return {c.key: getattr(obj, c.key)
            for c in sqlalchemy.inspect(obj).mapper.column_attrs}

def convert_datetime_to_string(data):
    for key, value in data.items():
        if isinstance(value, datetime.datetime):
            # Formatting the datetime object to 'dd/mm/yyyy' and time in 'HH:MM' 
            data[key] = value.strftime('%d/%m/%Y %H:%M')
    return data

def insert_data(data, table_class, db):
    """
    Creates a new record in the provided table.

    Args:
        db (Session): The sessionmaker instance to use for the query.
        data (dict): A dictionary containing all the column details.

    Returns:
        record: The newly created record object in the table.
    """
    try:
        new_meeting = table_class(**data)
        db.add(new_meeting)
        db.commit()

    except exc.IntegrityError as e:
        # Rollback the transaction in case of an error
        db.rollback()
        raise Exception(f"Error inserting record - IntegrityError: {e}") from e
 
    except Exception as e:
        # Rollback the transaction in case of an error
        db.rollback()
        raise Exception(f"Error inserting record: {e}") from e
    
    finally:
        # Close the session
        data.pop('questions_insights_list', None) # will work just for roles_dyk table
        record = get_record(data, table_class,db)
        return record
    
def get_record(data, table_class,db):
    """
    Get all records in the provided table.

    Args:
        db (Session): The sessionmaker instance to use for the query.
        data (dict): A dictionary containing all the column details as filters.

    Returns:
        records: all records matching the filter
    """
    # session = Session()
    try:
        # Construct a query based on the filter criteria
        query = db.query(table_class)
        for attr, value in data.items():
            if isinstance(value, tuple) and len(value) == 2:
                start_date, end_date = value
                query = query.filter(getattr(table_class, attr).between(start_date, end_date))
            else:
                query = query.filter(getattr(table_class, attr) == value)
        results = query.all()
        converted_data = []
        for result in results:
            unpacked_dict = sqlalchemy_obj_to_dict(result)
            
            if unpacked_dict.get("questions_insights_list"):
                unpacked_dict["questions_insights_list"] = get_decrypted_text(unpacked_dict["questions_insights_list"])
                unpacked_dict["questions_insights_list"] = ast.literal_eval(unpacked_dict["questions_insights_list"])
            if unpacked_dict.get("chat_json"):
                unpacked_dict["chat_json"] = get_decrypted_text(unpacked_dict["chat_json"])
                # print('unpacked_dict---------\n',unpacked_dict["chat_json"])
                pattern1 = r'\bnull\b'
                pattern2 = r'\bnan\b'
                pattern3 = r'\bNaN\b'
                unpacked_dict["chat_json"] = re.sub(pattern1, '0', unpacked_dict["chat_json"])
                unpacked_dict["chat_json"] = re.sub(pattern2, '0', unpacked_dict["chat_json"])
                unpacked_dict["chat_json"] = re.sub(pattern3, '0', unpacked_dict["chat_json"])
                unpacked_dict["chat_json"] = ast.literal_eval(unpacked_dict["chat_json"])
            
            # if unpacked_dict.get("speaker_max_audio"):
            #     unpacked_dict["speaker_max_audio"] = ast.literal_eval(get_decrypted_text(unpacked_dict["speaker_max_audio"]))
            # if unpacked_dict.get("mom_json"):
            #     unpacked_dict["mom_json"] = ast.literal_eval(get_decrypted_text(unpacked_dict["mom_json"]))
            # if unpacked_dict.get("body_agenda"):
            #     unpacked_dict["body_agenda"] = get_decrypted_text(unpacked_dict["body_agenda"])
            # if unpacked_dict.get("sara_agenda"):
            #     unpacked_dict["sara_agenda"] = ast.literal_eval(get_decrypted_text(unpacked_dict["sara_agenda"]))
            converted_data.append(convert_datetime_to_string(unpacked_dict)) 
            
        return converted_data
    except exc.SQLAlchemyError as e:
        raise Exception("Error filtering records:", e)

def get_limited_record(data, table_class,db, limit=100):
    """
    Get limited records in the chatdata table.

    Args:
        db (Session): The sessionmaker instance to use for the query.
        data (dict): A dictionary containing all the column details as filters.
        limit(int): max limit of records

    Returns:
        records: all records matching the filter
    """
    # session = Session()
    try:
        # Construct a query based on the filter criteria
        query = db.query(table_class)
        query = query.filter(table_class.created_by == data['created_by']).order_by(desc(table_class.id)).limit(limit)
        results = query.all()
        converted_data = []
        for result in results:
            unpacked_dict = sqlalchemy_obj_to_dict(result)
            
            if unpacked_dict.get("questions_insights_list"):
                unpacked_dict["questions_insights_list"] = get_decrypted_text(unpacked_dict["questions_insights_list"])
                unpacked_dict["questions_insights_list"] = ast.literal_eval(unpacked_dict["questions_insights_list"])
            if unpacked_dict.get("chat_json"):
                unpacked_dict["chat_json"] = get_decrypted_text(unpacked_dict["chat_json"])
                # print('unpacked_dict---------\n',unpacked_dict["chat_json"])
                pattern1 = r'\bnull\b'
                pattern2 = r'\bnan\b'
                pattern3 = r'\bNaN\b'
                unpacked_dict["chat_json"] = re.sub(pattern1, '0', unpacked_dict["chat_json"])
                unpacked_dict["chat_json"] = re.sub(pattern2, '0', unpacked_dict["chat_json"])
                unpacked_dict["chat_json"] = re.sub(pattern3, '0', unpacked_dict["chat_json"])
                unpacked_dict["chat_json"] = ast.literal_eval(unpacked_dict["chat_json"])
            converted_data.append(convert_datetime_to_string(unpacked_dict)) 
            
        return converted_data
    except exc.SQLAlchemyError as e:
        raise Exception("Error filtering records:", e)

def delete_record_by_id(data, table_class,db):
    """
    Deletes a record by its ID.

    Args:
        db (Session): The sessionmaker instance to use for the query.
        data (dict): The filter - id (int) in a dictionary to delete.

    Returns:
        bool: True if the meeting was deleted successfully, False otherwise.
    """
    meeting = db.query(table_class).filter(table_class.id == data["id"]).first()
    if meeting:
        db.delete(meeting)
        db.commit()
        return True
    return False

def get_data_by_user_id(created_by, table_class,db):
    """
    Fetches all records created by a specific user.

    Args:
        db (Session): The sessionmaker instance to use for the query.
        created_by_id (int): The user ID to filter by in the 'created_by' column.

    Returns:
        list: A list of objects that match the given creator ID.
    """
    return db.query(table_class).filter(table_class.created_by == created_by).all()

def alter_record(filter_data, update_data, table_class,db):
    """
    Updates a record in the provided table.

    Args:
        db (Session): The sessionmaker instance to use for the query.
        filter_data (dict): A dictionary containing all the column details for filtering
        update_data (dict): A dictionary containing all the column details to update

    Returns:
        record: The newly created record object in the table.
    """
    # session = Session()
    try:
        # Construct a query based on the filter criteria
        query = db.query(table_class)
        for attr, value in filter_data.items():
            query = query.filter(getattr(table_class, attr) == value)
        
        # Update the records with the new data
        for attr, value in update_data.items():
            query.update({getattr(table_class, attr): value})

        # Commit the changes
        db.commit()
        return("Database entry updated successfully!")

    except exc.IntegrityError as e:
        # Rollback the transaction in case of an error
        db.rollback()
        raise Exception(f"Error updating record - IntegrityError: {e}") from e
 
    except Exception as e:
        # Rollback the transaction in case of an error
        db.rollback()
        raise Exception(f"Error updating record: {e}") from e

    finally:
        record = get_record(filter_data, table_class,db)
        return record


# ********************************CRUD Helper Functions********************************    
def db_action(action, data, tbl_class, db, update_data=None):
    """
    General database interaction function to handle different actions
    such as insert, get, update, and delete based on the table class.
    
    :param action: A string that specifies the action to perform ('insert', 'get', 'update', 'delete')
    :param data: Data to be processed (could be data to insert, filter, or update)
    :param tbl_class: The name of the class representing the database table
    :param db: Database session or connection
    :param update_data: Data to update in case of update action
    :return: Result of the database operation or error message
    """
    # Mapping of table class names to class objects
    table_mapping = {
        "MasterP2Users": MasterP2Users,
        "MasterApps": MasterApps,
        "ChatData": ChatData,
        "RolesDyk": RolesDyk,
        "ChatCategory": ChatCategory,
        "Alias":Alias,
        "ProverseUserFeedback":ProverseUserFeedback
    }
    
    # Define master tables
    master_tables = {"MasterP2Users", "MasterApps"}
    
    # Actions mapping
    action_mapping = {
        "insert": insert_data,
        "get_all": get_record,
        "get_by_id": get_data_by_user_id,
        "update": alter_record,
        "delete": delete_record_by_id,
        "get_limited_records": get_limited_record
    }
    
    # Check if the table class exists in the mapping
    if tbl_class not in table_mapping:
        return f"The table {tbl_class} not found in database"
    
    # Check if the action is valid and in the mapping
    if action not in action_mapping:
        return "Invalid action"
    
    # Restrict insert and delete actions for master tables
    if action in {"insert", "delete"} and tbl_class in master_tables:
        return f"Action '{action}' is not allowed for the master table '{tbl_class}'"
    
    # Get the function to execute
    func = action_mapping[action]
    
    # Call the function based on the action type
    if action == "update":
        return func(data, update_data, table_mapping[tbl_class], db)
    else:
        return func(data, table_mapping[tbl_class], db)
    
