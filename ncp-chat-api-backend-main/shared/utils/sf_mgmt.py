from fastapi import HTTPException
import snowflake.connector
import pandas as pd
import os
from datetime import datetime
import ast
from dotenv import load_dotenv
from shared.utils.custom_logger import logger
from shared.utils.azure_blob import ProbotBlobHandler

load_dotenv()

ACCOUNT = os.getenv("SF_ACCOUNT")
DATABASE = os.getenv("SF_DATABASE")
SCHEMA = os.getenv("SF_SCHEMA")
FLAG = os.getenv("LOCAL_ENV_FLAG")
SAS_URL = os.getenv("CONTAINER_SAS_URL")
KEY = ast.literal_eval(os.getenv("ASTRO_AES_ENCRYPTION_KEY"))

current_year = int(datetime.now().year)
recent_three_years = f"{current_year-2}, {current_year-1}, {current_year}"

PROBOT_QUERY = f"""
SELECT
    DAY(POSTING_DATE) AS DAY,
    MONTH(POSTING_DATE) AS MONTH,
    YEAR(POSTING_DATE) AS YEAR,
    LEFT(COMPANY_CODE,2) AS COUNTRY,
    CASE WHEN BU_NAME IS NULL THEN 'Local' ELSE BU_NAME END AS BUSINESS_UNIT,
    COMPANY AS COMPANY,
    PC_DESCRIPTION AS PC_DESCRIPTION,
    SOURCE AS SOURCE,
    CASE WHEN SUB_PRODUCT_NAME IS NULL THEN 'Local Common' ELSE SUB_PRODUCT_NAME END AS SBU,
    MATERIAL_DESCRIPTION AS MATERIAL_DESCRIPTION,
    CATEGORY_LEVEL_1 AS CATEGORY_L1,
    CATEGORY_LEVEL_2 AS CATEGORY_L2,
    CATEGORY_LEVEL_3 AS CATEGORY_L3,
    CATEGORY_LEVEL_4 AS CATEGORY_L4,
    SUM(AMOUNT_IN_USD) AS SPEND_USD,
    LOCAL_CURRENCY AS LOCAL_CURRENCY_NAME,
    SUM(AMOUNT_IN_LC) AS SPEND_LOCAL_CURRENCY,
    TRADING_PARTNER_TYPE AS INTER_OR_THIRD,
    VENDOR_GROUP AS SUPPLIER,
    SUM(QUANTITY) AS QUANTITY,
    UOM AS QTY_UNITS,
    VENDOR AS VENDOR,
    CONCAT(DOCUMENT_NUMBER, FISCAL_YEAR, COMPANY_CODE, VENDOR_NAME) AS TRANSACTION_COUNT
FROM 
    DM_TT_ANALYTICS_SPEND
WHERE
    FISCAL_YEAR IN ({recent_three_years})
    AND INTER_OR_THIRD = 'Thirdparty'
    AND OPEX_CAPEX = 'Opex'
GROUP BY
    POSTING_DATE,
    COUNTRY,
    BU_NAME,
    COMPANY,
    PC_DESCRIPTION,
    SOURCE,
    SBU,
    MATERIAL_DESCRIPTION,
    CATEGORY_L1,
    CATEGORY_L2,
    CATEGORY_L3,
    CATEGORY_L4,
    VENDOR_GROUP,
    INTER_OR_THIRD,
    LOCAL_CURRENCY_NAME,
    SUPPLIER,
    UOM,
    VENDOR,
    TRANSACTION_COUNT
"""
# query to get the row count of the PROVAL_QUERY
ROW_COUNT_QUERY = f"""
SELECT COUNT(*) FROM (
    {PROBOT_QUERY}
) AS subq
"""


# Helper Function:
def replace_email_domain(email: str) -> str:
    """
    Replace the domain in an email address if it matches the old_domain.
    
    Args:
        email (str): The email address to update.
    
    Returns:
        str: The updated email address.
    """
    old_domain = 'mindsprint.com'
    new_domain = 'olamnet.com'
    if email.endswith("@" + old_domain):
        return email.split("@")[0] + "@" + new_domain
    return email


def pullUserData_fromSnowFlake_andStoreLocally(user_id, access_token, datastore_path, USER, ROLE="FR_CHATBOT_DEV_IT"):
    # Snowflake connection
    try:
        time_chk1 = datetime.now()
        print("connecting to Snowflake")
        logger.info("connecting to Snowflake")
        USER = replace_email_domain(USER) # Only for Mindsprint Users
        conn = snowflake.connector.connect(
                        user=USER,
                        account=ACCOUNT,
                        role=ROLE,
                        authenticator="oauth",
                        token=access_token,
                        database=DATABASE,
                        schema=SCHEMA,
                        client_session_keep_alive=True,
                        max_connection_pool=20
                        )
        logger.info("Successfully connected to Snowflake!!!!")
        time_chk2 = datetime.now()
        print(f"Time taken to connect to Snowflake: {time_chk2 - time_chk1} seconds")
    except Exception as e:
        err_msg = f"Error in connecting to Snowflake: {str(e)}"
        print(err_msg)
        logger.critical(err_msg)
        return {'transaction':False, 'message':f'Error in connecting to Snowflake: {str(e)}'}

    try:
        curr_date = datetime.now().strftime(("%Y-%m-%d"))
        print(f"*****************************Running query to pull the vendor_baseline_data row count from snowflake for the user: {USER}")
        # Execute the row count query:
        with conn.cursor() as cur:
            cur.execute(ROW_COUNT_QUERY)
            total_rows = cur.fetchone()[0]  # this will return the row count

        time_chk3 = datetime.now()
        print(f"Time taken to get the row count: {time_chk3 - time_chk2} seconds")
        print(f"Total rows to download: {total_rows}")

        logger.info(f"*****************************Running query to pull the vendor_baseline_data from snowflake for the user: {USER}")
        with conn.cursor() as cur:
            cur.execute(PROBOT_QUERY)
            all_dataframes = []
            rows_processed = 0
            for batch_df in cur.fetch_pandas_batches():
                # You can process each batch here if needed
                all_dataframes.append(batch_df)
                rows_processed += len(batch_df)
                print(f"Batch Size {len(batch_df)} rows. Cummulative Total: {rows_processed} rows. Cummulative %: {round((rows_processed/total_rows)*100,2)}%")
            
            time_chk4 = datetime.now()
            print(f"Time taken to get the data: {time_chk4 - time_chk3} seconds")
            # Combine all batches at the end
            vendor_baseline_data = pd.concat(all_dataframes, ignore_index=True)
            print(f"Complete! Total rows: {len(vendor_baseline_data)}")
        print(f"Probot User Data successfully retrieved from Snowflake")
        # Pre-Processing Baseine data:
        vendor_baseline_data["MATERIAL_DESCRIPTION"]=vendor_baseline_data["MATERIAL_DESCRIPTION"].str.upper()
        print(f"Data Pre-processed successfully")
        time_chk5 = datetime.now()        

        if FLAG == "LOCAL":
            vb_parquet_file = os.path.join(datastore_path, f"vendor_spend_baseline_{curr_date}.parquet")
            vb_csv_file = os.path.join(datastore_path, f"vendor_spend_baseline_{curr_date}.csv")
            vendor_baseline_data.to_csv(vb_csv_file, index=False)
            vendor_baseline_data.to_parquet(vb_parquet_file,index=False)
            message = 'Successfully fetched user data from snowflake and stored locally'
            time_chk6 = datetime.now()
            print(f"Time taken to store the data locally: {time_chk6 - time_chk5} seconds")
        else:
            # Create Blob uploader
            file_name=f"vendor_spend_baseline_{curr_date}.parquet.enc"
            handler = ProbotBlobHandler(container_sas_url=SAS_URL, encryption_key=KEY)
            is_file_uploaded = handler.check_for_file(env_name=FLAG, user_id=user_id, filename=file_name)
            if is_file_uploaded:
                message = 'Data already uploaded to Blob'
                return {'transaction':True, 'message':message}

            # Upload
            handler.upload_encrypted_parquet(vendor_baseline_data, 
                                              env_name=FLAG, 
                                              user_id=user_id, 
                                              filename=file_name)
            time_chk6 = datetime.now()
            print(f"Time taken to store the data to blob: {time_chk6 - time_chk5} seconds")
            message = 'Successfully fetched the data from snowflake and stored in Blob'
        return {'transaction':True, 'message':message}
        
    except Exception as e:
        err_msg = f"Error in running the SnowFlake Queries: {str(e)}"
        print(err_msg)
        logger.critical(err_msg)
        return {'transaction':False, 'message':'Error in running the SnowFlake Queries'}
    finally:
        print("closing connection to snowflake")
        conn.close()