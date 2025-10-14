from fastapi import HTTPException, APIRouter, Depends, Form, BackgroundTasks
from fastapi.security import HTTPBearer
from fastapi.responses import JSONResponse
import uuid
import os
import sys
import ast
import random
import base64
from pydantic import BaseModel,field_validator, ValidationError
from typing import List, Dict, Any, Optional, Literal
from datetime import datetime, timedelta, timezone
from dateutil.relativedelta import relativedelta
from sqlalchemy.orm import sessionmaker
import json

from shared.utils.authenticate_user import get_current_user
from shared.utils.common_utils import get_powerbi_access_token
from shared.utils.api_service import generate_openai_response,generate_openai_response_4o
from shared.utils.query_corrector import (
    load_category_mapping,
    load_category_df,
    create_category_mapping,
    correct_cat_level,
    correct_grouping_level,
    removing_quotes,
    bu_matching,
    correct_variable_identify,
    correct_pc_matching,
    correct_mat_desc_matching
)
from shared.utils.sf_mgmt import pullUserData_fromSnowFlake_andStoreLocally
from shared.prompt_library.prompts import (
    function_classification_prompt,
    ask_ten_questions_prompt,
    gen_ten_insights_prompt,
    phrasing_prompt_one_line,
    alias_prompt,
    multi_option_rephrase_prompt
)
from shared.prompt_library.prompts import phrasing_prompt
from shared.utils.custom_logger import logger
from shared.utils.api_service import generate_openai_response
from shared.query_templates.queries import (
    vendor_spend,
    general_spend_by_grouping,
    general_total_spend,
    unit_price
)
from shared.utils.db_connector import load_db, load_vendor_db
from shared.utils.database import check_email_users_DB, get_user_SF_role_WH
from shared.utils.pdb_encrypt import *
from shared.utils.key_vault import *
from shared.utils.database import db_action,get_db,encrypt_text
from shared.utils.azure_blob import ProbotBlobHandler
from azure.storage.blob import BlobServiceClient
from dotenv import load_dotenv, find_dotenv
from snowflake.connector import connect
import pandas as pd
from adoption_metrics import adoptionmetrics


# Fetch Encryption key from Azure Keyvault
env = os.getenv("LOCAL_ENV_FLAG")
if env in ("LOCAL", "DEV", "UAT", "PROD"):
    AES_SECRET_KEY = os.getenv("ASTRO_AES_ENCRYPTION_KEY")
else:
    AES_SECRET_KEY = get_keyvault_secret("ASTRO-AES-ENCRYPTION-KEY")

AES_SECRET_KEY = ast.literal_eval(AES_SECRET_KEY)

SAS_URL = os.getenv("CONTAINER_SAS_URL")

security = HTTPBearer()


#*****************************************Declare APIRouter*****************************************
router = APIRouter()

    
#***********************************Declare Pydantic Classes***********************************
class ChatHistory(BaseModel):
    """
    Represents a single entry in a chat history.

    Attributes:
        role (str): The role of the person in the chat, e.g., 'user' or 'assistant'.
        content (str): The content of the message in the chat.
    """

    # role: str
    content: str


class QueryInput(BaseModel):
    """
    Represents the input for generating a query, including the user's question and any relevant chat history.

    Attributes:
        user_question (str): The user's current question.
        chat_history (List[ChatHistory]): The history of chat messages prior to the current question.
    """

    user_question: str
    chat_id: Optional[str] = None


class PhraseRequest(BaseModel):
    user_question: str
    context: str


class PhraseResponse(BaseModel):
    response: str
    table: list


class UsageMetricRange(BaseModel):
    range: Literal['Current Month','Previous Month','Previous Three Months']

class UserFeedback(BaseModel):
    app_name: Literal['probot','executive_report','value_levers']
    description: str
    image_file: Optional[str] = None

    @field_validator('image_file')
    def validate_base64_image(cls, value):
        if value:
            try:
                # Validate if the image_file is properly base64 encoded
                base64.b64decode(value)
            except Exception:
                raise ValueError("Invalid base64-encoded image.")
        return value

#***************************Helper Functions for AES*************************
def encrypt_text(text):
    encrypted_data = encrypt_data(AES_SECRET_KEY, text.encode('utf-8'))
    return(encrypted_data)


#***********************************Helper Functions****************************************
def create_folder_if_not_exists(folder_path):
    # Check if the folder already exists
    if not os.path.exists(folder_path):
        try:
            # Create the folder
            os.makedirs(folder_path)
            print(f"Folder '{folder_path}' created successfully in root_directory.")
            return(1)
        except OSError as e:
            print(f"Error creating folder '{folder_path}': {e}")
            return(-1)
    else:
        print(f"Folder '{folder_path}' already exists in root_directory.")
        return(0)


def check_folder_if_exists(user_id):
    # Check if the folder already exists
    cwd = os.getcwd()
    logger.info(f"***************printing cwd:{cwd}")
    folder_name = rf"ncp_services/assets/user_data_store/{str(user_id)}"
    folder_path = os.path.join(cwd, folder_name)
    logger.info(f"***************printing folder_path:{folder_path}")
    if os.path.exists(folder_path):
        logger.info(f"Folder '{folder_path}' already exists in root_directory.")
        return True
    else:
        logger.info(f"Folder '{folder_path}' doesnt exists in root_directory.")
        return False


def update_UserDataStore_WithLocalData(file_path2):#file_path1, 
    try:
        spend_baseline_data = load_db()
        # spend_baseline_data.to_csv(file_path1)
        vendor_baseline_data = load_vendor_db()
        vendor_baseline_data.to_parquet(file_path2)
    except Exception as e:
        err_msg = f"Failure in add_files_to_local_store: Data Refresh falied for the user with error: {str(e)}"
        logger.error(err_msg)
        return{"message":err_msg}
    

def update_UserDataStore_WithSnowFlakeData(user_id, access_token, datastore_path, user_mail, user_sf_role):
    pull_data = pullUserData_fromSnowFlake_andStoreLocally(user_id, access_token, datastore_path, user_mail, user_sf_role)
    
    if pull_data['transaction']:
        logger.info('Successfully fetched the data from snowflake!!!')
        return {'transaction':True, 'message':'Successfully fetched the data from snowflake.'}
    else:
        logger.error('Error in fetching user data from snowflake!!!')
        return {'transaction':False, 'message':pull_data['message']}


def get_user_data(user_id):
    try:
        curr_date = datetime.now().strftime(("%Y-%m-%d"))
        if env == "LOCAL":
            cwd = os.getcwd()
            folder_name = rf"ncp_services/assets/user_data_store/{str(user_id)}"
            folder_path = os.path.join(cwd, folder_name)
            file2 = f"vendor_spend_baseline_{curr_date}.parquet"
            file_path2 = os.path.join(folder_path, file2)
            if os.path.exists(file_path2):
                vendor_baseline_data = pd.read_parquet(file_path2)
                logger.info('Users data retrieved Successfully!!!')
                return{'transaction':True,
                    "vendor_baseline_data":vendor_baseline_data,
                    "refresh_date":curr_date}
            else:
                logger.critical("User Data not present in the Local Datastore")
                return{'transaction':False, "message":"User Data not present in the Local Datastore"}
        else:
            file_name=f"vendor_spend_baseline_{curr_date}.parquet.enc"
            # Create Blob downloader
            handler = ProbotBlobHandler(container_sas_url=SAS_URL, encryption_key=AES_SECRET_KEY)
            # Check if the Blob Exists:
            file_exists = handler.check_for_file(env_name=env, user_id=user_id, filename=file_name)
            if not file_exists:
                message = 'User Data not present in the Blob'
                return {'transaction':False, 'message':message}
            # download data
            response = handler.download_and_decrypt_parquet(env_name=env,
                                                            user_id=user_id,
                                                            filename=file_name,
                                                            curr_date=curr_date)
            return response
    except Exception as e:
        err_msg = f"Failure in get_user_data: Data Fetch falied for the user with error: {str(e)}"
        logger.critical(err_msg)
        return{'transaction':False, "message":"Data Fetch falied for the user"}


def clear_files_from_local_store(folder_path, actual_files_set):
    try:
        for file_name in actual_files_set:
            file_path = os.path.join(folder_path, file_name)
            # Check if the file exists before attempting to delete
            if os.path.exists(file_path):
                os.remove(file_path)
                logger.info(f"Deleted: {file_path}")
            else:
                logger.info(f"File not found: {file_path}")
        logger.info("Deletion process completed.")
    except Exception as e:
        err_msg = f"Failure in clear_files_from_local_store: Data Refresh falied for the user with error: {str(e)}"
        logger.error(err_msg)
        return{"message":err_msg}


def local_datastore_refresh(user_id, access_token, user_email, user_sf_role, folder_path):
    try:
        response = create_folder_if_not_exists(folder_path)
        curr_date = datetime.now().strftime(("%Y-%m-%d"))
        file2 = f"vendor_spend_baseline_{curr_date}.parquet"
        file_path2 = os.path.join(folder_path, file2)
        if response == 0:
            # Folder Already exists:
            actual_files_set = set(os.listdir(folder_path))
            expected_files_set = set([file2])#file1, 
            logger.info(f"*********printing actual_files_set:{actual_files_set}")
            logger.info(f"*********printing expected_files_set:{expected_files_set}")
            if len(expected_files_set - actual_files_set) == 0:
                logger.info("Only today's files are present in the user directory")
                # current day's baseline and vendor baseline files are already present:
                if len(actual_files_set - expected_files_set) > 0:
                    # Older files are present alsong with the new ones:
                    logger.info("Older files are present along with the new ones, deleting old ones")
                    clear_files_from_local_store(folder_path, actual_files_set - expected_files_set)
                return{'transaction':True, "message":"Data already refreshed today for the user"}
            else:
                # current day's files are not present:
                clear_files_from_local_store(folder_path, actual_files_set)
                get_snow_data = update_UserDataStore_WithSnowFlakeData(user_id, access_token, folder_path, user_email, user_sf_role)
                end_time=datetime.now()
                if not get_snow_data['transaction']:
                    return{'transaction':False, "message":"Data refresh failed for the user"}

                return{'transaction':True, "message":"Data REFRESHED NOW for the user"}
        elif response == 1:
            get_snow_data = update_UserDataStore_WithSnowFlakeData(user_id, access_token, folder_path, user_email, user_sf_role)
            end_time=datetime.now()
            if not get_snow_data['transaction']:
                    return{'transaction':False, "message":"Data refresh failed for the user"}
            
            return{'transaction':True, "message":"Data REFRESHED NOW for the user"}
        else:
            # raise HTTPException(status_code=400, detail=f"{str(e)}")
            return{'transaction':False, "message":"Data refresh failed for the user"}

    except Exception as e:
        err_msg = f"Data Refresh falied for the user with error: {str(e)}"
        logger.error(err_msg)
        return{'transaction':False, "message":"Data refresh failed for the user"}


def remove_invalid_blob_files(env, user_id, file_name):
    handler = ProbotBlobHandler(container_sas_url=SAS_URL, encryption_key=AES_SECRET_KEY)
    files_list = handler.list_files_in_folder(env_name=env, user_id=user_id)
    if len(files_list) == 0:
        print(f"Folder not created (or) No files found in the Blob Datastore for the user")
        return
    invalid_files = [blob for blob in files_list if file_name not in blob]
    print(f"All files in the Blob Datastore: {files_list}")
    print(f"Required File: {file_name}")
    print(f"Invalid files in the Blob Datastore: {invalid_files}")
    # Delete all invalid/older files from the Blob Datastore
    if len(invalid_files) == 0:
        print(f"No invalid files found in the Blob Datastore for the user")
        return
    else:        
        response = handler.delete_files(env_name=env, user_id=user_id, files=invalid_files)
        print(response)


def blob_datastore_refresh(user_id, access_token, user_email, user_sf_role, folder_path):
    try:
        curr_date = datetime.now().strftime(("%Y-%m-%d"))
        file_name=f"vendor_spend_baseline_{curr_date}.parquet.enc"
        # Remove all other files except file_name:
        _ = remove_invalid_blob_files(env, user_id, file_name)
        handler = ProbotBlobHandler(container_sas_url=SAS_URL, encryption_key=AES_SECRET_KEY)
        is_file_uploaded = handler.check_for_file(env_name=env, user_id=user_id, filename=file_name)
        if is_file_uploaded:
            message = 'Data already uploaded to Blob'
            return {'transaction':True, 'message':message}
        else:
            get_snow_data = update_UserDataStore_WithSnowFlakeData(user_id, access_token, folder_path, user_email, user_sf_role)
            if not get_snow_data["transaction"]:
                return {
                    "transaction": False,
                    "message": "Data refresh failed for the user in Blob",
                }
            else:
                return {
                    "transaction": True,
                    "message": "Data REFRESHED NOW for the user in Blob",
                }
    except Exception as e:
        err_msg = f"Data Refresh falied for the user with error: {str(e)}"
        print(err_msg)
        return {"transaction": False, "message": "Data refresh failed for the user"}


def sf_datastore_refresh(user_id, access_token, user_email, user_sf_role):
    try:
        cwd = os.getcwd()
        folder_name = rf"ncp_services/assets/user_data_store/{str(user_id)}"
        folder_path = os.path.join(cwd, folder_name)
        logger.info(f"***************printing folder_path:{folder_path}")
        if env == "LOCAL":
            return local_datastore_refresh(user_id, access_token, user_email, user_sf_role, folder_path)
        else:
            return blob_datastore_refresh(user_id, access_token, user_email, user_sf_role, folder_path)

    except Exception as e:
        err_msg = f"Data Refresh falied for the user with error: {str(e)}"
        logger.error(err_msg)
        return{'transaction':False, "message":"Data refresh failed for the user"}


def get_object_size(obj: Any) -> int:
    """
    Calculate the memory usage of an object recursively.
    """
    size = sys.getsizeof(obj)
    print("obj type:", type(obj))
    print("obj size:",size)
    
    if isinstance(obj, dict):
        size += sum(get_object_size(value) for value in obj.values() if isinstance(value, (dict, pd.DataFrame, str)))
    elif isinstance(obj, pd.DataFrame):
        # Get memory usage of DataFrame in bytes
        size += obj.memory_usage(deep=True).sum()
    return size


def get_memory_usage(data: Dict[str, Any]) -> int:
    """
    Calculate the total memory usage of a all objects within the dictionary.
    """
    sum_var = sum(get_object_size(value) for value in data.values() if isinstance(value, (dict, pd.DataFrame, str)))
    return sum_var/(1024*1024)


def phrase_response_endpoint(request: PhraseRequest, user_id: int, user_email: str):
    """
    Receives a user question and context, processes it to generate a response.

    Args:
        request (PhraseRequest): A request object containing the user's question and the context.

    Returns:
        PhraseResponse: A response object containing the generated answer or error message.
    """
    user_DataStore = get_user_data(user_id)
    user_name = " ".join(user_email.split('@')[0].split('.')).title()
    if user_DataStore['transaction']:
    # print('request.context--------',request.context)
        if request.context == 'no_matching_func' or request.context == '"no_matching_func"':
            return {'transaction':True,
                'response' : f"Sorry {user_name}, I currently don't have the functionalities to answer that question.",
                'table' : [],
                'function_id': 0,
                'is_not_answered' : 1,
                'function_name' : 'None'
            }
        else:
            vendor_baseline_data = user_DataStore['vendor_baseline_data']
            background_info = eval(request.context)
            df_table = background_info['dataframe']
            # print('background_info["narrative"]---------------\n',background_info["narrative"])
            if background_info['function_id'] != 1:
                if len(df_table) == 1 and background_info['table_empty'] == 0:
                    return {'transaction':True,
                            'response':f"Hello {user_name}! Looks like I don't have the data to answer your question. How can I assist you further?", 
                            'table':[], 
                            'function_id':background_info['function_id'], 
                            'is_not_answered' : 0,
                            'function_name' : background_info['function_name']
                            }
                elif len(df_table) == 2:
                    response = generate_openai_response(
                        phrasing_prompt_one_line.format(
                            user_question=request.user_question, context=df_table
                        )
                    )
                    return {'transaction':True,
                            'response':response, 
                            'table':df_table, 
                            'function_id':background_info['function_id'], 
                            'is_not_answered' : 0,
                            'function_name' : background_info['function_name']
                            }
                else:
                    pass
            else:
                pass

            response = generate_openai_response(
                phrasing_prompt.format(
                    user_question=request.user_question, context=background_info["narrative"]
                )
            )

            return {'transaction':True,
                    'response':response, 
                    'table':df_table, 
                    'function_id':background_info['function_id'], 
                    'is_not_answered' : 0,
                    'function_name' : background_info['function_name']
                    }
    else:
        return {'transaction':False,
                'response' : "Sorry, I am not able to answer that question.",
                'table' : [],
                'function_id': 0,
                'is_not_answered' : 1,
                'function_name' : 'None'
                }

def transform_dataframe(df):
    #Split the 'alias' column
    df['alias'] = df['alias'].str.split(',')
    df = df.explode('alias')
    df['alias'] = df['alias'].str.strip()
    #Group by alias and create value_list
    result = df.groupby('alias').apply(lambda x: [{"mapping": row['mapping'], "dimension": row['dimension']} for _, row in x.iterrows()]).reset_index()
    result.columns = ['alias_name', 'value_list']
    result['value_list'] = result['value_list'].apply(json.dumps)
    return result

def rephrase_alias(alias,question):
    alias_df=pd.DataFrame(alias)
    alias_df=alias_df.filter(["dimension","value","alias"])
    add_row={"dimension":"COMPANY","value":"Olam Agri","alias":"Olam Agri"}
    # add_row2={"dimension":"CATEGORY_L3","value":"Other Insurance","alias":"Other Insurance L3"}
    # add_row3={"dimension":"CATEGORY_L3","value":"Insurance","alias":"Other Insurance L3"}
    alias_df1=pd.concat([alias_df,pd.DataFrame([add_row])])
    alias_df1=alias_df1.rename(columns={"value":"mapping"})
    alias_df1['alias'] = alias_df1['alias'].fillna(alias_df1['mapping'])
    # add trading alias to identify all trading SBUs
    mask = (alias_df1['mapping'].str.contains('Trading', case=False, na=False)) & (alias_df1['dimension'] == 'SBU')
    alias_df1.loc[mask, 'alias'] = 'Trading'
    #new alias names added for following mappings:
    mask2 = (alias_df1['mapping'].str.contains('CFSG', case=False, na=False)) & (alias_df1['dimension'] == 'BU')
    alias_df1.loc[mask2, 'alias'] = 'CFSG'     
    mask3 = (alias_df1['mapping'].str.contains('wood', case=False, na=False)) & (alias_df1['dimension'] == 'BU')
    alias_df1.loc[mask3, 'alias'] = 'Wood' 
    mask4 = (alias_df1['mapping'].str.contains('MRO', case=False, na=False)) & (alias_df1['dimension'] == 'CATEGORY_L1')
    alias_df1.loc[mask4, 'alias'] = 'Maintenance Repair and Operations' 
    alias_df1=transform_dataframe(alias_df1) #Transform df to new structure- [alias_name],[value_list]
    row_index = alias_df1.loc[alias_df1['alias_name'] == 'Maintenance Repair and Operations'].index[0]
    alias_df1.loc[row_index, 'alias_name'] = 'Maintenance, Repair and Operations'
    alias_dict = alias_df1.set_index('alias_name')['value_list'].to_dict()
    
    for key, value in alias_dict.items():
        alias_dict[key] = json.loads(value)
    for key in alias_dict:
        if len(alias_dict[key]) == 1:
            alias_dict[key] = alias_dict[key][0]

    response = generate_openai_response_4o(alias_prompt.format(
            alias_dict=alias_dict,
            user_question=question))
    
    return response

#***************************************FastAPI Routes***************************************
@router.get("/retreive_user_data")
async def retreive_user_data(get_snowflake_data: int, authorization: str = Depends(security),db: sessionmaker = Depends(get_db)):
    """
    Route Updates or Refreshes the user data stored in the local data store.
    The user's source data is fetched using OAuth based snowflake connection, so each user will
    have access to the data that is visible to them in Snowflake (with RLS implemented).

    Args:
        authorization: to get the user-id mapping in the DB

    Raises:
        HTTPException: If an error occurs during updation or retreival of user data, raises HTTP 400 with a detailed error message.

    Returns:
        dict: A dictionary containing a message.
    """

    try:
        access_token = authorization.credentials
        user_email = get_current_user(access_token)
        id = check_email_users_DB(user_email,db)

        logger.info(f'Retrieving data for user------>{user_email}')

        user_sf = get_user_SF_role_WH(user_email,db) #App id no longer needed
        if not user_sf:
            logger.error("User details not found in master_sf_users table.")
            return JSONResponse({'transaction':False, 'status_code': 400,  "message":"User details not found in master_sf_users table."})
        
        # Update/Refresh the Local User Data-Store:
        start_time=datetime.now()
        refresh_message = sf_datastore_refresh(id, access_token, user_email, user_sf["role"])
        end_time=datetime.now()
        time_taken_retrieve=(end_time-start_time).total_seconds()
        print("time_taken_retrieve:",time_taken_retrieve)

        if refresh_message['transaction']:
            logger.info(str(refresh_message['message']))
            return JSONResponse({'transaction':True, "message":refresh_message['message']})
        else:
            err_msg = "Data refresh failed for the user"
            logger.critical(err_msg)
            return JSONResponse({'transaction':False, 'status_code': 400, "message":err_msg})
    except Exception as e:
        err_msg = f"Error in retreive_user_data: {str(e)}"
        logger.critical(err_msg)
        return JSONResponse({'transaction':False, 'status_code': 400, "message":"Data refresh failed for the user"})


@router.post("/send_query")
async def send_query(data: QueryInput, authorization: str = Depends(security), db: sessionmaker = Depends(get_db)):
    """
    Processes the user's question and chat history to generate a query response.

    This function connects to a Snowflake database using environment variables for credentials,
    executes SQL queries to fetch expenditure data across various categories and vendors for specific years,
    and then writes this data into CSV files for local use.

    The function handles two distinct queries:
    1. A general expenditure data query across predefined categories and business units.
    2. A vendor-specific expenditure data query that excludes specific suppliers.


    Args:
        data (QueryInput): The input data containing the user's question and the chat history.

    Raises:
        HTTPException: If an error occurs during query generation, raises HTTP 500 with a detailed error message.

    Returns:
        dict: A dictionary containing the generated query after necessary corrections.
        PhraseResponse: A response object containing the generated answer or error message.
    """
    logger.info('entered the api')
    start_time = datetime.now()
    try:
        access_token = authorization.credentials
        user_email = get_current_user(access_token)
        id = check_email_users_DB(user_email,db)
         #load_category_mapping()

        user_DataStore = get_user_data(id)
        if user_DataStore['transaction']:
            # baseline_data = user_DataStore['baseline_data']
            vendor_baseline_data = user_DataStore['vendor_baseline_data']
            currency_list = "','".join(str(i) for i in vendor_baseline_data['LOCAL_CURRENCY_NAME'].dropna().unique())
            pc_list = "','".join(str(i) for i in vendor_baseline_data['PC_DESCRIPTION'].dropna().unique())
            company_list = "','".join(str(i) for i in vendor_baseline_data['COMPANY'].dropna().unique())
            sbu_list = "','".join(str(i) for i in vendor_baseline_data['SBU'].dropna().unique())
            bu_list = "','".join(str(i) for i in vendor_baseline_data['BUSINESS_UNIT'].dropna().unique())
            country_list = "','".join(str(i) for i in vendor_baseline_data['COUNTRY'].dropna().unique())
        else:
            logger.critical("Failed to fetch the data for the user")
            return {'transaction':False, 'statusCode': 400, "message":"Failed to fetch the data for the user"}
        category_map = load_category_df(vendor_baseline_data)
        question_change = False
        if data.chat_id is None:
            chat_id = uuid.uuid4()
            chat_history = []
        else:
            #get records with same chat_id
            chat_id = data.chat_id
            get_data = {
                    'chat_thread_id': chat_id,
                    'created_by' : id
            }
            existing_records = db_action('get_all', get_data, 'ChatData', db)
            # existing_records = sorted(existing_records, key=lambda d: d['id'])
            latest_record = existing_records[-1]
            try:
                if latest_record['chat_json']['response']['status'] == 'False':
                    #final_question=generate_openai_response(prompt=multi_option_rephrase_prompt.format(original_user_question=latest_record['chat_json']['user_question'],search_scopes=latest_record['chat_json']['response']['return_statement'],user_selected_scope=data.user_question))
                    final_question = latest_record['chat_json']['user_question'] + ' ' +latest_record['chat_json']['response']['return_statement']+' '+ data.user_question
                    question_change = True
            except:
                pass
            try:
                if latest_record['chat_json']['response']['alias_prompt'] == 'True':
                    final_question = 'original question: '+latest_record['chat_json']['user_question'] +'. AI assistant response: '+latest_record['chat_json']['response']['return_statement']+ '. user specified mapping: ' + data.user_question
                    question_change = True
            except:
                pass
            
            
            existing_records = existing_records[-3:]
            chat_history = []
            for ind,i in enumerate(existing_records):
                if ind < len(existing_records)-1:
                    tmp = {'user_question_'+str(ind+1): existing_records[ind]['chat_json']['user_question'],
                        'function_name_'+str(ind+1): existing_records[ind]['function_name'],
                        'response_'+str(ind+1): existing_records[ind]['chat_json']['response']}
                else:
                    try:
                        gpt_table = existing_records[ind]['chat_json']['table']
                        # gpt_table = pd.DataFrame(gpt_table[1:],columns=gpt_table[0])
                        tmp = {'user_question_'+str(ind+1): existing_records[ind]['chat_json']['user_question'],
                        'function_name_'+str(ind+1): existing_records[ind]['function_name'],
                        'response_'+str(ind+1): existing_records[ind]['chat_json']['response'] + '\n\n'+ str(gpt_table[:20])}
                    except:
                        tmp = {'user_question_'+str(ind+1): existing_records[ind]['chat_json']['user_question'],
                        'function_name_'+str(ind+1): existing_records[ind]['function_name'],
                        'response_'+str(ind+1): existing_records[ind]['chat_json']['response']}
                        # 'tabel_'+str(ind+1): existing_records[ind]['chat_json']['table_response']}
                chat_history.append(tmp)
        
        if not question_change:
            final_question = data.user_question
        #print("================FINAL QUESTION==============",final_question)
        # print('chat_history-------------------',chat_history)
        categories = {'CATEGORY_L1':category_map['CATEGORY_L1'].unique().tolist(),
                      'CATEGORY_L2':category_map['CATEGORY_L2'].unique().tolist(),
                      'CATEGORY_L3':category_map['CATEGORY_L3'].unique().tolist(),
                      'CATEGORY_L4':category_map['CATEGORY_L4'].unique().tolist()}
        
        #rephrase question to get correct value for alias
        alias=db_action("get_all",{'app_id':1},"Alias",db)
        rephrased_question = eval(rephrase_alias(alias, final_question))
        #print("===============542================",rephrased_question)

        if rephrased_question[0]: #if alias in question mapped to only 1 value or no rephrasing required
            final_question = rephrased_question[1]
        else: #if alias in question mapped to more than 1 value
            end_time = datetime.now()
            insert_data = {
                            'app_id' : 1,   
                            'created_by' : id,    
                            'chat_thread_id' : chat_id,
                            'chat_category_id' : 0,
                            'is_not_answered' : 0,
                            'function_name' : 'no response',
                            'chat_json' : encrypt_text(json.dumps({'user_question':final_question,'response':{'alias_prompt':'True', 'return_statement':rephrased_question[1] }})),
                            'updated_by' : id,
                            'is_active' : 1,
                            'is_liked' : 0, 
                            'response_time': round((end_time - start_time).total_seconds())
                            }
            try:
                # Inserting the data to chatdata table
                insert = db_action('insert', insert_data, 'ChatData', db)[0]
            except Exception as e:
                err_msg = f"Failed to insert the chat data type-1 into DB for the user: {str(e)}"
                logger.error(err_msg)
                return {'transaction':False, 'statusCode': 402, "message":err_msg}
            chat_thread = [{
                        "id":insert['id'], 
                        "query":data.user_question, 
                        "response":rephrased_question[1], 
                        "table_response": []
                        }]
            logger.info("successfull response type-1 generated from send_query!!")
            return {'transaction':True, 'chat_thread': chat_thread, 'chat_id': chat_id}
        # print("===============QUESTION==============",final_question)
        # pc = eval("['"+pc_list+"']")
        bu = eval("['"+bu_list+"']")
        sbu = eval("['"+sbu_list+"']")
        l1 = category_map['CATEGORY_L1'].unique().tolist()
        l2 = category_map['CATEGORY_L2'].unique().tolist()
        l3 = category_map['CATEGORY_L3'].unique().tolist()
        l4 = category_map['CATEGORY_L4'].unique().tolist()
        company = eval("['"+company_list+"']")
        supplier = list(vendor_baseline_data['SUPPLIER'].dropna().unique())
        column_name = ['BU']*len(bu) + ['SBU']*len(sbu) + ['CATEGORY_L1']*len(l1) + ['CATEGORY_L2']*len(l2) + ['CATEGORY_L3']*len(l3) + ['CATEGORY_L4']*len(l4) + ['COMPANY']*len(company) + ['supplier_names']*len(supplier)
        priority = [1]*len(bu) + [2]*len(sbu) + [1]*len(l1) + [2]*len(l2) + [3]*len(l3) + [4]*len(l4) + [0]*len(company) + [0]*len(supplier)
        df_allitems = pd.DataFrame({'column_value': bu+sbu+l1+l2+l3+l4+company+supplier, 'column_name': column_name, 'priority': priority})        
        # df_allitems.to_csv('df_allitems.csv')
        start_time1 = datetime.now()
        prompt_var=function_classification_prompt.format(
                category_l1=categories['CATEGORY_L1'],
                category_l2=categories['CATEGORY_L2'],
                category_l3=categories['CATEGORY_L3'],
                category_l4=categories['CATEGORY_L4'],
                currency_list = currency_list,
                pc_list = pc_list,
                company_list = company_list,
                sbu_list = sbu_list,
                bu_list = bu_list,
                country_list = country_list,
                user_question=final_question,
                chat_history=str(chat_history),
            )
        #print('PROMPTTTTTTTTTTTTT',prompt_var)
        query = generate_openai_response(prompt_var)
        end_time1 = datetime.now()
        first_gpt_time = round((end_time1-start_time1).total_seconds())
        # category_mapping = load_category_df()
        #print('before corrected_query-------------------',query)
        identifier_result = correct_variable_identify(query,df_allitems, vendor_baseline_data['BUSINESS_UNIT'].dropna().unique())
        #print('identifier_result-----------------',identifier_result)
        if identifier_result['status'] == 'False':
            end_time = datetime.now()
            insert_data = {
                            'app_id' : 1,    #ncp/finance
                            'created_by' : id,    
                            'chat_thread_id' : chat_id,
                            'chat_category_id' : 0,
                            'is_not_answered' : 0,
                            'function_name' : 'no response',
                            'chat_json' : encrypt_text(json.dumps({'user_question':final_question,'response':identifier_result})),
                            'updated_by' : id,
                            'is_active' : 1,
                            'is_liked' : 0, # -1 dislike, 0 no-Action, 1 liked
                            'response_time': round((end_time - start_time).total_seconds())
                            }
            try:
                # Inserting the data to chatdata table
                insert = db_action('insert', insert_data, 'ChatData', db)[0]
            except Exception as e:
                err_msg = f"Failed to insert the chat type-2 data into DB for the user: {str(e)}"
                logger.error(err_msg)
                return {'transaction':False, 'statusCode': 402, "message":err_msg}
            chat_thread = [{
                        "id":insert['id'], 
                        "query":data.user_question, 
                        "response":identifier_result['return_statement'], 
                        "table_response": []
                        }]
            logger.info("successfull response type-2 generated from send_query!!")
            return {'transaction':True, 'chat_thread': chat_thread, 'chat_id': chat_id}
        
        else:
            query = identifier_result['return_statement']
            category_map_df = create_category_mapping(category_map)
            corrected_query = correct_cat_level(query, category_map_df)
            corrected_query = correct_grouping_level(corrected_query)
            corrected_query = removing_quotes(corrected_query)
            corrected_query = correct_pc_matching(corrected_query, vendor_baseline_data['PC_DESCRIPTION'].dropna().unique())
            corrected_query_final = correct_mat_desc_matching(corrected_query, vendor_baseline_data['MATERIAL_DESCRIPTION'].dropna().unique())
            if corrected_query_final['multiple_mat_desc']=='False':
                end_time = datetime.now()
                insert_data = {
                                'app_id' : 1,   
                                'created_by' : id,    
                                'chat_thread_id' : chat_id,
                                'chat_category_id' : 0,
                                'is_not_answered' : 0,
                                'function_name' : 'no response',
                                'chat_json' : encrypt_text(json.dumps({'user_question':final_question,'response':{'alias_prompt':'True', 'return_statement':corrected_query_final['return_statement'] }})),
                                'updated_by' : id,
                                'is_active' : 1,
                                'is_liked' : 0, 
                                'response_time': round((end_time - start_time).total_seconds())
                                }
                try:
                    # Inserting the data to chatdata table
                    insert = db_action('insert', insert_data, 'ChatData', db)[0]
                except Exception as e:
                    err_msg = f"Failed to insert the chat type-3 data into DB for the user: {str(e)}"
                    logger.error(err_msg)
                    return {'transaction':False, 'statusCode': 402, "message":err_msg}
                chat_thread = [{
                            "id":insert['id'], 
                            "query":data.user_question, 
                            "response":corrected_query_final['return_statement'], 
                            "table_response": []
                            }]
                logger.info("successfull response type-3 generated from send_query!!")
                return {'transaction':True, 'chat_thread': chat_thread, 'chat_id': chat_id}
            else:
                corrected_query_final = corrected_query_final['return_statement']
            # corrected_query_final = bu_matching(corrected_query,baseline_data['BUSINESS_UNIT'].dropna().unique())
            end_time2 = datetime.now()
            query_corrector_time = round((end_time2-end_time1).total_seconds())
    except Exception as e:
        logger.critical(str(e))
        return {'transaction':False, 'statusCode': 400, "message":f"Failed to fetch the data for the user: {str(e)}"}

    # print('corrected_query_final-------------------',corrected_query_final)
    request = PhraseRequest(user_question=final_question, context=corrected_query_final)
    # Sending data to phraseResponse and getting the answer
    response = phrase_response_endpoint(request, id, user_email)
    end_time3 = datetime.now()
    responser_time = round((end_time3-end_time2).total_seconds())
    if response['transaction']:

        # print('response----------------',response['response'])
        response['user_question'] = final_question
        end_time = datetime.now()
        response.pop('transaction')
        insert_data = {
            'app_id' : 1,    #ncp/finance
            'created_by' : id,    
            'chat_thread_id' : chat_id,
            'chat_category_id' : response.pop('function_id'),
            'is_not_answered' : response.pop('is_not_answered'),
            'function_name' : response.pop('function_name'),
            'chat_json' : encrypt_text(json.dumps(response)),
            'updated_by' : id,
            'is_active' : 1,
            'is_liked' : 0, # -1 dislike, 0 no-Action, 1 liked
            'response_time': round((end_time - start_time).total_seconds())
        }
        try:
            # Inserting the data to chatdata table
            insert = db_action('insert', insert_data, 'ChatData', db)[0]
        except Exception as e:
            err_msg = f"Failed to insert the chat type-4 data into DB for the user: {str(e)}"
            logger.error(err_msg)
            return {'transaction':False, 'statusCode': 402, "message":err_msg}
        
        chat_thread = [{
                        "id":insert['id'], 
                        "query":data.user_question, 
                        "response":response['response'], 
                        "table_response": response['table']
                        # "chat_history": chat_history #uncomment if required
                        }]
        logger.info("successfull response type-4 generated from send_query!!")
        return {'transaction':True, 'chat_thread': chat_thread, 'chat_id': chat_id}
    else:
        logger.info(response['message'])
        return {'transaction':False, 'statusCode': 402, "message":response['message']}


@router.post("/is_liked")
async def like_dislike_feature(db_id: int, like_dislike: int, chat_comment: str = '', authorization: str = Depends(security), db: sessionmaker = Depends(get_db)):
    """
        Receives whether a user liked the response, processes it to update the DB.

        Args:
            like_dislike: -1 dislike, 1 liked
            db_id: the unique id of the DB entry.
            chat_comment: the comment of the user on the generated response
    """
    try:
        access_token = authorization.credentials
        user_email = get_current_user(access_token)
        id = check_email_users_DB(user_email,db)

        data = {
            'id' : db_id
        }
        update_data = {
                    'is_liked' : like_dislike, 
                    'chat_comment': chat_comment
                    }
        # Updating the data to chatdata table
        update = db_action('update', data, 'ChatData', db, update_data)
        return JSONResponse({'transaction':True, "message":"User impression stored to database successfully"})

    except Exception as e:
        logger.error(str(e))
        return JSONResponse({'transaction':False, "message":f"Failed to store the user impression: {str(e)}"})


def background_gen_dyk_surprise_me(id,db):
    """
    Generates or retrieves insights for loading page.

    Exceptions:
        HTTPException: Raises HTTP status 400 if there are any issues during the database connection,
        data retrieval, file writing processes or OpenAI calls.

    Returns:
        dict: A success message with the insight which is randomly selected.
    """
    try:
        logger.info("background_gen_dyk_surprise_me background process started!!")
        data = {"role_id":id}
        user_DataStore = get_user_data(id)
        logger.info(f"*****************************got into first if")
        record = db_action("get_all", data, "RolesDyk", db)
        prev_questions = ""
        prev_insights = ""
        refresh_date = 0
        thirty_days_ago = 1
        if len(record)!=0:
            logger.info(f"*****************************already generated if")
            prev_questions = record[0]["questions_list"]["questions"]
            prev_insights = record[0]["questions_list"]["insights"]

            logger.info("$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$44")
            # Assuming Global_SF_DataStore[id]["refresh_date"] is in the format 'YYYY-MM-DD'
            refresh_date_str = record[0]['updated_at']
            logger.info(refresh_date_str)
            if refresh_date_str!=None:
                refresh_date = datetime.strptime(refresh_date_str, '%d/%m/%Y %H:%M')
                logger.info(str(refresh_date))
                logger.info("$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$44")
                # Calculate the date 30 days ago from today
                thirty_days_ago = datetime.now() - timedelta(days=30)

        # Check if the refresh date is older than 30 days ago
        if refresh_date < thirty_days_ago or len(record)==0:
            logger.info(f"*****************************first time generated")
            logger.info("$$$$$$$$$$$$$$$$$$$$$$$$GENERATING QUESTIONS AND INSIGHTS$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$44")
            # df = user_DataStore["baseline_data"]
            # category_map = load_category_mapping()
    
            # questions = generate_openai_response(
            #         ask_ten_questions_prompt.format(
            #         dataframe =df,
            #         previous_questions = prev_questions,
            #         category_mapping=category_map
            #     )
            # )
            # print(questions)
            # questions = ast.literal_eval(questions)
            # print(questions)
            questions = ["What is the total spend in USD for the month of January in 2022?",
                        "Which company had the highest number of transactions in July 2024?",
                        "What is the most common source of transactions?",
                        "Which category L1 has the highest spend for the year 2024?"]
            # insights = generate_openai_response(
            #         gen_ten_insights_prompt.format(
            #         dataframe =df,
            #         previous_insights = prev_insights,
            #         category_mapping=category_map
            #     )
            # )
            # print(insights)
            # insights = ast.literal_eval(insights)
            insights = ["The total spend for Non-commodity procurement (NCP) in January 2022 was 75.9 M USD.", 
                        "The company with the highest number of transactions in July 2024 was Crown Flour Mill",
                        "The most common source of transactions is the Purchase Order (PO)",
                        "The Category with the highest NCP spend in the year 2024 is 'LOGISTICS'."]
            
            logger.info(f"background_gen_dyk_surprise_me *****insights*****")
            logger.info(f"Insights: {str(insights)}")
            
            questions_list = {"questions": questions,
                            "insights": insights}
            
            if len(record)==0:
                db_data = {'role_id': id,
                        'questions_insights_list':encrypt_text(str(questions_list))}
            
                _ = db_action("insert", db_data, "RolesDyk", db)
                return{"Success":"DYK Insights and Surprise me Questions has been generated."}
            else:
                db_update_data = {'questions_insights_list': encrypt_text(str(questions_list))}
            
                _ = db_action("update", data, "RolesDyk", db, db_update_data)
                return{"Success":"DYK Insights and Surprise me Questions has been updated."}
    
    except Exception as e:
        logger.error(str(e))
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/init_gen_dyk_surprise_me")
async def init_gen_dyk_surprise_me(background_tasks: BackgroundTasks,
                                   authorization: str = Depends(security),
                                   db: sessionmaker = Depends(get_db)):
    """
    Generates or retrieves insights for loading page.

    Exceptions:
        HTTPException: Raises HTTP status 400 if there are any issues during the database connection,
        data retrieval, file writing processes or OpenAI calls.

    Returns:
        dict: A success message with the insight which is randomly selected.
    """
    try:
        access_token = authorization.credentials
        user_email = get_current_user(access_token)
        id = check_email_users_DB(user_email,db) 
        logger.info("Initializing background task to generate DYK insights")
        background_tasks.add_task(background_gen_dyk_surprise_me,id,db)
        return{"Success":"Initiated background task"}
    except Exception as e:
        logger.error(str(e))
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/surprise_me")
async def surprise_me(authorization: str = Depends(security),
              db: sessionmaker = Depends(get_db)) -> dict:
    try:
        access_token = authorization.credentials
        user_email = get_current_user(access_token)
        id = check_email_users_DB(user_email,db) 

        data = {"role_id":id}

        
        record = db_action("get_all", data, "RolesDyk", db)
        if len(record)!=0:
            questions = record[0]["questions_insights_list"]["questions"]
            return{"Question":random.choice(questions)}   
        else:
            raise HTTPException(status_code=400, detail="Data is not pulled yet from Snowflake.")
    except Exception as e:
        logger.error(str(e))
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/dyk")
async def dyk(authorization: str = Depends(security),
              db: sessionmaker = Depends(get_db)) -> dict:
    """
    Function to get random seeded insights on the user's data.
    """
    try:
        access_token = authorization.credentials
        user_email = get_current_user(access_token)
        id = check_email_users_DB(user_email,db)

        data = {"role_id":id}

        
        record = db_action("get_all", data, "RolesDyk", db)
        if len(record)!=0:
            insights = record[0]["questions_insights_list"]["insights"]
            return{"Insight":random.choice(insights)}
        else:
            raise HTTPException(status_code=400, detail="Data is not pulled yet from Snowflake.")
    except Exception as e:
        logger.error(str(e))
        raise HTTPException(status_code=400, detail=str(e))


def get_default_questions(category, app_id, db):
    data = {
            "id": category,
            "app_id": app_id
            }
   
    record = db_action("get_all", data, "ChatCategory", db)
    return record[0]['default_question']
 

def fetch_questions_by_category(db, category: int, app_id: int, id: int):
    """
    Function Fetches and filters questions by category
    Returns: a question
    """
 
    data = {"app_id":app_id,
            "chat_category_id": category,
            "created_by":id
            }
   
    record = db_action("get_limited_records", data, "ChatData", db)
    # Extract questions and ensure they are strings
    questions = []
    if len(record)!=0:
        for row in record:
            user_question = row['chat_json'].get('user_question', None)
            if user_question and len(user_question) > 0:
                    questions.append(user_question)
        if len(questions) > 10:
        # Return 1 random question from the questions list
            return random.choice(questions)
        else:
            # If there are fewer than 10 valid questions, return default questions
            return get_default_questions(category, app_id, db)
    else:
        # If there are fewer than 10 valid questions, return default questions
        return get_default_questions(category, app_id, db)
 

@router.get("/suggested_questions")
async def suggest_questions(authorization: str = Depends(security),
              db: sessionmaker = Depends(get_db)) -> dict:
    """
    Function to suggest questions to users. Suggests 3 default questions when there are less than 10
    questions in chat_data table in DB. When there are more questions, it gives a set of 3 random questions
 
    Exceptions:
        HTTPException: Raises HTTP status 500 if there are any issues during the database connection,
        data retrieval, or file writing processes.
 
    Returns:
        dict: A list of questions.
    """

    try:
        app_id = 1 # app_id for NCP VA Chat Bot
        access_token = authorization.credentials
        user_email = get_current_user(access_token)
        id = check_email_users_DB(user_email,db)
        chatcategory = [1,2,3]
        suggested_questions = []

        for category in chatcategory:
            ques = fetch_questions_by_category(db, category, app_id, id)
            suggested_questions.append(ques)

        return {"suggested_questions": suggested_questions}

    except Exception as e:
        logger.error(str(e))
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/usage_metrics")
async def usage_metrics(input: UsageMetricRange, authorization: str = Depends(security), db: sessionmaker = Depends(get_db)):
    try:
        range = input.range
        today = datetime.today().date()
        first_day_of_current_month = today.replace(day=1)
        from_date = first_day_of_current_month
        to_date = today
        if range == 'Previous Month':
            last_day_of_previous_month = first_day_of_current_month - timedelta(days=1)
            from_date = last_day_of_previous_month.replace(day=1)
            to_date = last_day_of_previous_month
        elif range == 'Previous Three Months':
            first_day_of_previous_three_months = (first_day_of_current_month - relativedelta(months=3)).replace(day=1)
            from_date = first_day_of_previous_three_months
            last_day_of_previous_month = first_day_of_current_month - timedelta(days=1)
            to_date = last_day_of_previous_month
        print("****************************************from_Date:", from_date, "to_Date:", to_date)
        get_data = {
                'created_at': (from_date,to_date)
        }
        existing_records = db_action('get_all', get_data, 'ChatData', db)
        fields_to_extract = ["app_id", "created_by",
        "is_liked", "chat_comment", "function_name", "is_not_answered",
        "response_time", "query_tokens", "response_tokens", "created_at"]

        # Extract the specific fields from each dictionary
        filtered_data = [
            {field: d[field] for field in fields_to_extract} 
            for d in existing_records
        ]
        print("length of existing_records:", len(existing_records))
        return JSONResponse({"data":filtered_data})
    except Exception as e:
        logger.error(str(e))
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/get_powerbi_token")
async def get_powerbi_token(authorization: str = Depends(security),db: sessionmaker = Depends(get_db)):
    """
    Fetches the Auto Token with client credentials.

    Args:
        authorization: to get the user-id mapping in the DB

    Raises:
        HTTPException: If an error occurs during deletion of user data from the local store, raises HTTP 400 with a detailed error message.

    Returns:
        dict: A JSON containing a token.
    """

    try:
        access_token = authorization.credentials
        user_email = get_current_user(access_token)
        id = check_email_users_DB(user_email,db)
        # Check if the user folder is already persent and has some files in it:
        token = get_powerbi_access_token()
        if token:
            logger.info("Successfully returning Power BI access token!!")
            return JSONResponse({"token":token})
        else:
            error_message = "Error in geenrating get_powerbi_token - Possible fix: check validity of APP credentials"
            logger.critical(error_message)
            raise HTTPException(status_code=400, detail=error_message)
    except Exception as e:
        error_message = f"Error in geenrating get_powerbi_token: {str(e)}"
        logger.error(error_message)
        raise HTTPException(status_code=400, detail=error_message)

@router.get("/logout_user")
async def logout_user(authorization: str = Depends(security),db: sessionmaker = Depends(get_db)):
    """
    Clears the local data store of the user data.

    Args:
        authorization: to get the user-id mapping in the DB

    Raises:
        HTTPException: If an error occurs during deletion of user data from the local store, raises HTTP 400 with a detailed error message.

    Returns:
        dict: A dictionary containing a message.
    """

    try:
        access_token = authorization.credentials
        user_email = get_current_user(access_token)
        id = check_email_users_DB(user_email,db)
        # Check if the user folder is already persent and has some files in it:
        cwd = os.getcwd()
        folder_name = rf"ncp_services/assets/user_data_store/{str(id)}"
        folder_path = os.path.join(cwd, folder_name)
        logger.info(f"***************printing folder_path:{folder_path}")
        if os.path.exists(folder_path):
            user_files = os.listdir(folder_path)
            if len(user_files)>0:
                clear_files_from_local_store(folder_path, user_files)
                return JSONResponse({"message":"User data cleared successfully!!!!!!!!!!!!!"})
            else:
                return JSONResponse({"message":"The user data store is empty, looks like its already cleared."})
        else:
            return JSONResponse({"message":"The user data store does not exist."})
    except Exception as e:
        error_message = f"Error in logout_user: {str(e)}"
        logger.error(error_message)
        raise HTTPException(status_code=400, detail=error_message)

@router.post("/proverse_user_feedback")
async def get_user_feedback(input: UserFeedback, authorization: str = Depends(security), db: sessionmaker = Depends(get_db)):
    """
    Function to store user feedback in the database and upload an image to Azure Blob Storage.

    Args:
        input: UserFeedback object containing the feedback data, including the base64-encoded image.
        authorization: JWT token used to map the user in the database.
        db: sessionmaker object to interact with the database.

    Raises:
        HTTPException: 
            - If the image file is not provided or invalid, raises HTTP 400 with a detailed error message.
            - If an error occurs during the database operation, raises HTTP 400 with a detailed error message.

    Returns:
        dict: A dictionary containing a success message if the feedback and image are successfully stored.
    """
    try:
        access_token = authorization.credentials
        user_email = get_current_user(access_token)
        id = check_email_users_DB(user_email,db)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S__%f')[:-3]
        blob_name = f"PROVERSE/{env}/user_feedback/{id}/{timestamp}.jpg"
        sas_url = os.environ.get('SAS_URL')
        blob_service_client = BlobServiceClient(account_url=sas_url)
        container_name = "project-astro"
        container_client = blob_service_client.get_container_client(container_name)
        # Check if the container exists and create it if it does not
        try:
            container_client.get_container_properties()
        except Exception as e:
            # Create the container if it does not exist
            container_client.create_container()
        blob_client = container_client.get_blob_client(blob_name)

        # Validate and decode the base64 image file
        if input.image_file:
            try:
                image_data = base64.b64decode(input.image_file)
                blob_client.upload_blob(image_data, overwrite=True)
                app_id_map = {'probot':1,'executive_report':3,'value_levers':5}
                # Encrypt and store feedback data
                data = {
                    "created_by": id,
                    "app_id": app_id_map.get(input.app_name),
                    "description": input.description,
                    "image_path": blob_name
                }
                db_action("insert", data, "ProverseUserFeedback", db)
            except Exception as image_error:
                raise HTTPException(status_code=400, detail=f"Invalid image data: {str(image_error)}")
        else:
            raise HTTPException(status_code=400, detail="No image file provided.")
        
        return JSONResponse({"message": "User feedback stored successfully"})

    except Exception as e:
        error_message = f"Error in get_user_feedback: {str(e)}"
        logger.error(error_message)
        raise HTTPException(status_code=400, detail=error_message)
    
@router.get("/send_adoption_metrics")
async def send_adoption_metrics(authorization: str = Depends(security),db: sessionmaker = Depends(get_db)):
    """
    Prepares the Adoption Metrics Data and sends it out as an Attachement in a Mail.

    Args:
        authorization: to get the user-id mapping in the DB

    Raises:
        HTTPException: If an error occurs during deletion of user data from the local store, raises HTTP 400 with a detailed error message.

    Returns:
        dict: A JSON containing a token.
    """

    try:
        access_token = authorization.credentials
        user_email = get_current_user(access_token)
        _ = check_email_users_DB(user_email,db)
        # Trigger Adoption Metrics Function:
        response = adoptionmetrics.main()
        if response.get('status'):
            logger.info("Successfully sent the mail!!")
            return JSONResponse({'transaction':True, 'status_code': 200, "message":'Successfully sent the mail!!'})
        else:
            error_message = "Error in send_adoption_metrics - Possible fix: check validity of Email credentials"
            logger.critical(error_message)
            raise HTTPException(status_code=400, detail=error_message)
    except Exception as e:
        error_message = f"Error in send_adoption_metrics- {e}."
        logger.error(error_message)
        return JSONResponse({'transaction':False, 'status_code': 400, "message":error_message})