import sqlalchemy as sa
from  sqlalchemy import create_engine
import pandas as pd
from dotenv import load_dotenv, find_dotenv
from pathlib import Path
from psycopg2 import sql
from datetime import datetime
import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.application import MIMEApplication
from datetime import datetime, timedelta
import glob
# Load config variables from .env file
_ = load_dotenv(find_dotenv())

def getDB():
    db_user = os.getenv("DB_USER")
    db_password = os.getenv("DB_PASSWORD")
    db_host = os.getenv("DB_HOST")
    db_port = os.getenv("DB_PORT")
    db_name = os.getenv("DB_NAME")
    connection_string = f"postgresql://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"
    engine = create_engine(connection_string)
    return engine

def constructSQLFilesPath(fileName):
    cwd = os.getcwd()
    script_path = os.path.join(cwd,"adoption_metrics/scripts",fileName)
    return script_path

def executeSQL(script_path):
    with open(script_path, 'r') as file:
        query = file.read()
        query = query.replace('project_astro_schema',os.getenv("DB_SCHEMA"))
    engine = getDB()
    with engine.connect() as conn:
        query = sa.text(query)
        df = conn.execute(query)
        rows = df.fetchall()
        df_Data = pd.DataFrame(rows, columns=df.keys())
    return df_Data

def getDailyUserAdoption():
    script_path = constructSQLFilesPath("DailyUserAdoption.sql")
    print("Daily User Adoption::Data Preparation-->Started")
    df_Data = executeSQL(script_path)
    print("Daily User Adoption::Data Preparation-->Ended")
    return df_Data

# User Querying Count
def getUserQueryingCount():
    script_path = constructSQLFilesPath("UserQueryingCount.sql")
    print("User Querying Count::Data Preparation-->Started")
    df_Data = executeSQL(script_path)
    print("User Querying Count::Data Preparation-->Ended")
    return df_Data

# Weekly Engagement
def getWeeklyEngagement():
    script_path = constructSQLFilesPath("WeeklyEngagement.sql")
    print("Weekly Engagement::Data Preparation-->Started")
    df_Data = executeSQL(script_path)
    print("Weekly Engagement::Data Preparation-->Ended")
    return df_Data

# Liked/Disliked and Feedback
def getVotedAndComment():
    script_path = constructSQLFilesPath("VotedAndComments.sql")
    print("Voted and Comments::Data Preparation-->Started")
    df_Data = executeSQL(script_path)
    print("Voted and Comments::Data Preparation-->Ended")
    # # 1 refers to Liked, -1 refers to Disliked
    # df_Data = df_Data[
    #                     (df_Data['Liked/Disliked'].isin(['Liked','Disliked'])) | 
    #                     (df_Data['Comment On Query'].notna())
    #                 ]
    # notna() --> detect non-missing values in a DataFrame or Series(i.e., not NaN, None, or NaT))
    return df_Data

def getActiveChatUsersData():
    script_path = constructSQLFilesPath("ActiveChatUsersData.sql")
    print("Chat::Data Preparation-->Started")
    df_Data = executeSQL(script_path)
    print("Chat::Data Preparation-->Ended")
    return df_Data

def getUsers():
    script_path = constructSQLFilesPath("UsersData.sql")
    print("Users::Data Preparation-->Started")
    df_Data = executeSQL(script_path)
    print("Users::Data Preparation-->Ended")
    return df_Data

def getActiveSignedUpUsersCount():
    script_path = constructSQLFilesPath("ActiveSignUpUsersCount.sql")
    print("ActiveSignInUsersCount::Data Preparation-->Started")
    df_Data = executeSQL(script_path)
    print("ActiveSignInUsersCount::Data Preparation-->Ended")
    activeSignedUpUsersCount = df_Data.iloc[0, 0]
    return activeSignedUpUsersCount

def getActiveChatUsersCount(df):
    active_chat_users_count = df[df['is_active'] == 1]['created_by'].nunique()
    return active_chat_users_count

def getActiveUsersPercentage(df):
    active_chat_users_count = getActiveChatUsersCount(df)
    active_signed_up_users_count = getActiveSignedUpUsersCount()
    getActiveUsersPercentage = (active_chat_users_count/active_signed_up_users_count)*100 if active_signed_up_users_count>0 else 0
    return getActiveUsersPercentage

def getPreviousPeriod(df):
    current_period = df['updated_at'].max()
    previous_period = current_period - pd.Timedelta(days=6)
    return previous_period

def getPreviousActiveUsers(df):
    try:
        previous_period = getPreviousPeriod(df)
        previous_active_users = df[(df['is_active'] == 1) & (df['updated_at'] <= previous_period)]['created_by'].unique()
        # Convert the array to a list
        previous_active_users = previous_active_users.tolist()
    except Exception as e:
        print(f"An error occurred: {e}")
    return previous_active_users

def getCurrentActiveUsers(df):
    previous_period = getPreviousPeriod(df)
    current_active_users = df[(df['is_active'] == 1) & (df['updated_at'] > previous_period)]['created_by'].unique()
    current_active_users = current_active_users.tolist()
    return current_active_users

def getChurnRate(df):
    try:
        previous_active_users = getPreviousActiveUsers(df)
        current_active_users = getCurrentActiveUsers(df)
        churned_customers = set(previous_active_users) - set(current_active_users)
        churn_rate = (len(churned_customers) / len(previous_active_users))* 100 if len(previous_active_users) > 0 else 0
    except Exception as e:
        print(f"An error occurred: {e}")
    return churn_rate

def getRetentionRate(df):
    previous_active_users = getPreviousActiveUsers(df)
    current_active_users = getCurrentActiveUsers(df)
    retained_customers  = set(previous_active_users) & set(current_active_users)
    retention_rate = (len(retained_customers) / len(previous_active_users))* 100 if len(previous_active_users) > 0 else 0
    return retention_rate

def getAverageResponseTime(df):
    average_response_time = df['response_time'].mean()
    return average_response_time

def getAverageChatPerUser(df):
    average_chats_per_user = df.groupby('created_by')['chat_thread_id'].count().mean()
    return average_chats_per_user

def calculateCurrentWeekAdoptionRate(df):
    # Ensure 'updated_at' is in datetime format
    df['updated_at'] = pd.to_datetime(df['updated_at'])
    # Create a 'week' column representing the week of each 'updated_at' date
    df['week'] = df['updated_at'].dt.to_period('W')
    # Find the first active week for each user
    df['first_active_week'] = df.groupby('created_by')['updated_at'].transform('min').dt.to_period('W')
    total_users_set = set(df['created_by'])
    current_week = df['week'].max()
    new_users_for_current_week = set(df[df['first_active_week'] == current_week]['created_by'])
    adoption_rate = (len(new_users_for_current_week) / len(total_users_set) * 100) if len(total_users_set) > 0 else 0
    return adoption_rate

def getUserMetrics():
    df_ActiveChatUsersData = getActiveChatUsersData()
    print("Users Metrics::Data Preparation-->Started")
    df_ActiveChatUsersData['response_time'] = pd.to_numeric(df_ActiveChatUsersData['response_time'], errors='coerce')
    df_ActiveChatUsersData['updated_at'] = pd.to_datetime(df_ActiveChatUsersData['updated_at'], errors='coerce')
    df_ActiveChatUsersData['created_at'] = pd.to_datetime(df_ActiveChatUsersData['created_at'], errors='coerce')
    df_ActiveChatUsersData['week'] = df_ActiveChatUsersData['updated_at'].dt.to_period('W')
    # Calculate Metrics
    # 1. Active Users
    active_users_percentage = getActiveUsersPercentage(df_ActiveChatUsersData)
    # 2. Churn Rate
    churn_rate = getChurnRate(df_ActiveChatUsersData)
    # 3. Retention Rate
    retention_rate = getRetentionRate(df_ActiveChatUsersData)
    # 4. Engagement
    average_chats_per_user = getAverageChatPerUser(df_ActiveChatUsersData)
    average_response_time = getAverageResponseTime(df_ActiveChatUsersData)
    # 5. Weekly Product Adoption Rate
    weekly_product_adoption_rate = calculateCurrentWeekAdoptionRate(df_ActiveChatUsersData)
    # 6. Store Metrics in DataFrame
    metrics_df = pd.DataFrame({
        "Metric": [
            "Active Users(%)",
            "Churn Rate (%)",
            "Retention Rate (%)",
            "Average Chats per User",
            "Average Response Time (seconds)",
            "Weekly Product Adoption Rate (%)"
        ],
        "Value": [ 
        round(active_users_percentage, 2),
            round(churn_rate, 2),
            round(retention_rate, 2),
            round(average_chats_per_user, 2),
            round(average_response_time, 2),
            round(weekly_product_adoption_rate, 2)
        ]
    })
    formula_explanation_lst = ['Unique Active Users Engaged in Chat/Total Signed Up Users',
                               'Churned Users this week/Total users at the begining of the week', 
                               'Retained Users this week/Total users at the begining of the week',
                               'Avg.Chats Per User[user1:3, user2:2, user3:1,  (3 + 2 + 1) ÷ 3 = 2.0)]',
                               'Total Response time / Count',
                               'Unique New Users in Current Week / Unique Total Users']
    metrics_df['Explanation'] = formula_explanation_lst
    print("Users Metrics::Data Preparation-->Ended")
    return metrics_df

def getFileNameWithDateRange():
    # Split the filename and extension
    file_name = os.getenv('OUTPUT_EXCEL_FILENAME')
    fileName, extension = file_name.rsplit('.', 1)
    # Get the current date
    current_date = datetime.now()
    # Calculate the start and end date of the current week (assuming week starts on Monday)
    start_of_week = current_date - timedelta(days=current_date.weekday())
    end_of_week = start_of_week + timedelta(days=6)
    # Format the dates as strings
    start_of_week_str = start_of_week.strftime('%Y-%m-%d')
    end_of_week_str = end_of_week.strftime('%Y-%m-%d')
    file_name_with_date_range = f"{fileName}_{start_of_week_str}_to_{end_of_week_str}.{extension}"
    return file_name_with_date_range

def highlight_max_week(df):
    try:
        # Convert Date column to datetime
        df['Date'] = pd.to_datetime(df['Date'], errors='coerce')
        
        # Convert to week periods
        df['Week'] = df['Date'].dt.to_period('W')
        
        # Get max week
        max_week = df['Week'].max()
        
        # Create a boolean mask for max week rows
        mask = df['Week'] == max_week
        
        # Define the styling function
        def highlight_max(x):
            return ['background-color: yellow' if mask.iloc[i] else '' 
                   for i in range(len(df))]
        
        # Apply the styling
        df.style.apply(highlight_max, axis=0)
        return df
    except Exception as e:
        print(f"An error occurred: {e}")
        return df

def writeDataFrameToExcel():
    df_User_Metrics = getUserMetrics()
    df_Daily_User_Adoption = getDailyUserAdoption()
    # df_Daily_User_Adoption = highlight_max_week(df_Daily_User_Adoption)
    df_User_Querying_Count = getUserQueryingCount()
    df_Weekly_Engagement = getWeeklyEngagement()
    df_Votes_Comments = getVotedAndComment()

    fileName = getFileNameWithDateRange()
    cwd = os.getcwd()
    file_path = os.path.join(cwd,"adoption_metrics/output",fileName)
    # Delete all .xlsx files in the folder
    for file in glob.glob(os.path.join("adoption_metrics/output", '*.xlsx')):
        os.remove(file)
    with pd.ExcelWriter(file_path, engine='xlsxwriter') as writer:
        df_User_Metrics.to_excel(writer, sheet_name='User Metrics', index=False)
        df_Daily_User_Adoption.to_excel(writer, sheet_name='Daily User Adoption', index=False)
        df_User_Querying_Count.to_excel(writer, sheet_name='User Querying Count', index=False)
        df_Weekly_Engagement.to_excel(writer, sheet_name='Weekly Engagement', index=False)
        df_Votes_Comments.to_excel(writer, sheet_name='Votes and Comments', index=False)
        workbook = writer.book
        ws_User_Metrics = writer.sheets['User Metrics']
        ws_Daily_User_Adoption = writer.sheets['Daily User Adoption']
        ws_User_Querying_Count = writer.sheets['User Querying Count']
        ws_Weekly_Engagement = writer.sheets['Weekly Engagement']
        ws_Votes_and_Comments = writer.sheets['Votes and Comments']

        dfList = [df_User_Metrics,
                df_Daily_User_Adoption,
                df_User_Querying_Count,
                df_Weekly_Engagement,
                df_Votes_Comments ]

        lstWorksheets = [ws_User_Metrics,
                        ws_Daily_User_Adoption,
                        ws_User_Querying_Count,
                        ws_Weekly_Engagement,
                        ws_Votes_and_Comments]
    
        # Define a format for the header cells
        header_format = workbook.add_format({
            'bg_color': '#00008B',  # Dark blue background color
            'font_color': '#FFFFFF',  # White font color
            'bold': True,
            'text_wrap': False,
            'valign': 'top',
            'align': 'center',
            'border': 1
        })

        for index, (dfObj, wsObj) in enumerate(zip(dfList, lstWorksheets)):
            for col_num, value in enumerate(dfObj.columns.values):
                max_length = max(dfObj[value].astype(str).map(len).max(), len(value)) + 2
                wsObj.set_column(col_num, col_num, max_length)
                wsObj.write(0, col_num, value, header_format)
    print(f"DataFrames have been successfully written to {fileName}")

def getCurrentWeekRange():
    current_date = datetime.now()
    # Calculate the start and end date of the current week (assuming week starts on Monday)
    start_of_week = current_date - timedelta(days=current_date.weekday())
    end_of_week = start_of_week + timedelta(days=6)
    # Format the dates as strings
    start_of_week_str = start_of_week.strftime('%Y-%m-%d')
    end_of_week_str = end_of_week.strftime('%Y-%m-%d')
    file_name_with_date_range = f"from {start_of_week_str} to {end_of_week_str}."
    return file_name_with_date_range

def send_mail_linux():
    try:
        file_name_with_date_range = getCurrentWeekRange()
        sender_email = os.getenv('FROM_EMAIL')
        password = os.getenv('FROM_EMAIL_PWD')
        subject = f"Probot Weekly Usage - KPI Metrics {file_name_with_date_range}"
        recipients = os.getenv('TO_EMAILS').split(';')
  
        fileName = getFileNameWithDateRange()
        cwd = os.getcwd()
        file_path = os.path.join(cwd,"adoption_metrics/output",fileName)
        smtp_server = 'webmail.olamnet.com'
        smtp_port = 587
        msg = MIMEMultipart()
        body = f"""
            <html>
            <body>
                <p>Hi Team,</p>
                <p>Please find attached the adoption metrics report for Probot Production usage for last week {file_name_with_date_range}</p>
                <p>Thanks,<br>Team Astro</p>
            </body>
            </html>
            """
        msg.attach(MIMEText(body, "html"))
        # section 1 to attach file
        with open(file_path,'rb') as file:
            # Attach the file with filename to the email
            msg.attach(MIMEApplication(file.read(), Name=fileName))
        msg['From'] = sender_email
        msg['To'] = ', '.join(recipients)
        msg['Subject'] = subject
     
        smtp_obj = smtplib.SMTP(smtp_server, smtp_port)
        
        smtp_obj.starttls()
        
        smtp_obj.login(sender_email, password)
       
        smtp_obj.sendmail(sender_email, recipients, msg.as_string())
        # smtp_obj.quit()
    except Exception as e:
        print(e)

def send_mail_windows():
    import win32com.client as win32
    import os  
    resp_dict = {"status": False, "msg": None, "data": None}
    to_emails = os.getenv('TO_EMAILS').split(';')
    file_name_with_date_range = getCurrentWeekRange()
    try:
        fileName = getFileNameWithDateRange()
        cwd = os.getcwd()
        file_path = os.path.join(cwd,"adoption_metrics/output",fileName)
        subject = f"Probot Weekly Usage - KPI Metrics {file_name_with_date_range}"
        if not os.path.exists(file_path):
            resp_dict['msg'] = f"File not found: {file_path}"
            return resp_dict
        from_email = os.getenv('FROM_EMAIL')  
        # Loop through each recipient and send mail
        for to_email in to_emails:
            outlook = win32.Dispatch('outlook.application')
            mail = outlook.CreateItem(0)
            mail.To = to_email
            mail.Subject = subject
            mail.HTMLBody = f"""
            <html>
            <body>
                <p>Hi Team,</p>
                <p>Please find attached the adoption metrics report for Probot Production usage for last week {file_name_with_date_range}</p>
                <p>Thanks,<br>Team Astro</p>
            </body>
            </html>
            """
            mail.Attachments.Add(file_path)
            mail.Send()
        resp_dict['msg'] = "Mail sent successfully with attachment."
        resp_dict["status"] = True

    except Exception as e:
        resp_dict['msg'] = f"An error occurred: {e}"
        print(e)
    
    return resp_dict

def main():
    try:
        writeDataFrameToExcel()
        if os.getenv('LOCAL_ENV_FLAG') == 'LOCAL':
            send_mail_windows()
        else:
            send_mail_linux()
        return {"status": True, "message": "Mail sent successfully with attachment."}
    except Exception as e:
        print(e)
        return {"status": False, "message": f"An error occurred: {e}"}

if __name__ == "__main__":
    main()
