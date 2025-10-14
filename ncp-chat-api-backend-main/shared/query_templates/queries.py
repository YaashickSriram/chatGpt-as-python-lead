import calendar
import pycountry
import numpy as np
# from shared.utils.db_connector import load_fertilizer_breakdown
import pandas as pd
from datetime import date,datetime
from fuzzywuzzy import process,fuzz
import re
from shared.utils.custom_logger import logger
current_year = int(datetime.now().year)
current_month = datetime.now().strftime("%B")
current_month_int = int(datetime.now().month)
current_month_list = list(range(1,int(datetime.now().month+1)))
current_day = int(datetime.now().strftime("%d"))
exclude_current_day_list = list(range(int(datetime.now().day)+1,32))

def min_difference(nums):
    # Sort the list
    nums.sort()

    # Initialize the minimum difference to a large value
    min_diff = float("inf")

    # Iterate through the list to find the minimum difference between consecutive elements
    for i in range(len(nums) - 1):
        diff = nums[i + 1] - nums[i]
        min_diff = min(min_diff, diff)

    return min_diff

def country_code_to_name(code): #replace country code with country name
    try:
        return pycountry.countries.get(alpha_2=code).name
    except AttributeError:
        return code
    
def table_formatter(df):
    if isinstance(df, pd.Series):
        df = df.to_frame().reset_index()
    COLUMN_DICT = {
            "COUNTRY": "Country",
            "BUSINESS_UNIT": "Business Unit",
            "COMPANY": "Company",
            "PC_DESCRIPTION": "Profit Center",
            "SOURCE": "Source",
            "SBU": "Sub Business Unit",
            "MATERIAL_DESCRIPTION": "Material Description",
            "CATEGORY_L1": "Category L1",
            "CATEGORY_L2": "Category L2",
            "CATEGORY_L3": "Category L3",
            "CATEGORY_L4": "Category L4",
            "INTER_OR_THIRD": "Inter Or Third",
            "VENDOR":"Vendor ID",
            "SUPPLIER": "Supplier",
            "YEAR": "Year",
            "MONTH": "Month",
            "quarter": "Quarter",
            "SPEND_USD": "Spend in USD",
            "LOCAL_CURRENCY_NAME": "Local Currency",
            "QUANTITY":"Quantity",
            "QTY_UNITS":"Quantity Units",
            "SPEND_LOCAL_CURRENCY": "Spend in Local Currency",
            "TRANSACTION_COUNT": "Transaction Count",
            "UNIT_PRICE": "Avg Unit Price in USD",
            "YOY_CHANGE": "Year on Year Change%",
            "QoQ_CHANGE": "Quarter on quarter Change%",
            "MOM_CHANGE": "Month on Month Change%",
                    }
    
    existing_columns = [col for col in COLUMN_DICT.keys() if col in df.columns]
    df=df.replace(np.inf, 'NA')
    # Reorder the DataFrame columns
    df_reordered = df[existing_columns]

    df_reordered.rename(columns=COLUMN_DICT, inplace=True)
    
    month_mapping = {1:'January', 2:'February', 3:'March', 4:'April', 5:'May', 6:'June',
                     7:'July', 8:'August', 9:'September', 10:'October', 11:'November', 12:'December'}
    if 'Month' in df_reordered.columns:
        if df_reordered['Month'].dtypes=='int64':
            
            df_reordered['Month'] = df_reordered['Month'].map(month_mapping)
    if 'Country' in df_reordered.columns:
        df_reordered['Country'] = df_reordered['Country'].apply(country_code_to_name)
    columns_to_have_no_decimals = ["Year", "Transaction Count"]

    for column in columns_to_have_no_decimals:
        if column in df_reordered.columns:
            df_reordered[column] = df_reordered[column].astype(int)

    # Columns to replace NaN or empty values with 0
    columns_to_replace = ["Spend in USD", 
                          "Spend in Local Currency", "Transaction Count", 
                          "Year on Year Change%", "Quarter on quarter Change%"]
    
    for column in columns_to_replace:
        if column in df_reordered.columns:
            df_reordered[column] = df_reordered[column].fillna(0)        
    
    final_df = [df_reordered.columns.tolist()] + df_reordered.values.tolist()

    return final_df


def general_total_spend(df, 
                        years, 
                        month=None, 
                        growth=False,
                        growth_quarter=False,
                        quarter=[],
                        local_currency=False, 
                        currency=None,
                        transaction=None):
    """
    Calculate total spend per year and optionally compute growth percentage between years.

    Args:
        df (DataFrame): The pandas DataFrame containing expenditure data.
        years (list of int): List of years to analyze.
        month (int, optional): Specific month to filter data.
        growth (bool, optional): Flag to calculate year-on-year growth if True.
        growth_quarter (bool, optional): Whether to calculate growth between quarters.
        quarter (list, optional): check for quarter
        local_currency (bool, optional): Flag to check for local currency
        currency (string, optional): Flag to check for local currency name

    Returns:
        dict: Narrative of total spend and growth, if calculated.
    """

    function_name = ('general_total_spend(baseline_data, years={}, month={}, growth={}, local_currency={}, currency={}, growth_quarter={}, quarter={})').format(years, month, growth, local_currency, currency, growth_quarter, quarter)
    logger.info(function_name)
    used_month_list = False
    if growth_quarter:
        growth = True
    if growth and quarter != []:
        growth_quarter = True
    if current_year in years and (growth or growth_quarter):
        month = current_month_list
        used_month_list = True
    suffix = ''

    # filter by year month
    df1 = df[df["YEAR"].isin(years)]
    if len(years) == 1 and years[0] == current_year and df1.empty and not month:
        df1 = df[df["YEAR"] == current_year-1]

    if month:
        if isinstance(month, int):
            df1 = df1[(df1["MONTH"] == month)]
        if isinstance(month, list):
            df1 = df1[df1["MONTH"].isin(month)]
            if used_month_list:
                df1 = df1[~((df1['MONTH'] == current_month_int) & (df1['DAY'].isin(exclude_current_day_list)))]
    if local_currency and currency:
        df1 = df1[(df1["LOCAL_CURRENCY_NAME"] == currency)]

    # df1['MONTH'] = df1['MONTH'].apply(lambda x: calendar.month_name[x])

    if growth and transaction!=True:
        if not growth_quarter:
            df1 = df1.groupby("YEAR")["SPEND_USD"].sum().reset_index()
            groups = df1.sort_values("YEAR")
            df1["YOY_CHANGE"] = (
                groups["SPEND_USD"]
                .pct_change()
                .where(groups["YEAR"].diff() == min_difference(years))
                * 100
            )

            df1.replace([np.inf, -np.inf], 0, inplace=True)
            df1.loc[df1['YEAR']==min(df1['YEAR']), 'YOY_CHANGE'] = 'NA'
        if growth_quarter:
            df1 = df1.groupby(['YEAR','MONTH'])["SPEND_USD"].sum().reset_index()
            # if month:
                # month_mapping = {
                #                 'January': 1, 'February': 2, 'March': 3, 'April': 4, 'May': 5, 'June': 6,
                #                 'July': 7, 'August': 8, 'September': 9, 'October': 10, 'November': 11, 'December': 12
                #             }
                # df1['MONTH'] = df1['MONTH'].map(month_mapping)
            df1['date'] = pd.to_datetime(df1[['YEAR','MONTH']].assign(day=1))         
            df1['quarter'] = df1['date'].dt.to_period('Q')
            df1['quarter'] = df1['quarter'].astype(str).str[-2:]
            df1 = df1.groupby('quarter').agg({'SPEND_USD': 'sum'}).reset_index()
            if quarter != []:
                df1 = df1[(df1["quarter"].isin(quarter))]
            df1['QoQ_CHANGE'] = df1['SPEND_USD'].pct_change() * 100
            df1.replace([np.inf, -np.inf], 0, inplace=True)
            df1["QoQ_CHANGE"] = df1["QoQ_CHANGE"].round(2)

            df1[['year', 'quarter_number']] = df1['quarter'].str.split('Q', 1, expand=True)
            df1.loc[df1['quarter_number']==min(df1['quarter_number']), 'QoQ_CHANGE'] = 'NA'
            df1 = df1.drop(['year', 'quarter_number'],axis=1)

        if current_year in years:
            suffix += f". Dont forget to mention that all spends are from January to {current_month}"

        return {"narrative": f"""Total spend by year and growth %: {table_formatter(df1)}{suffix}""", 
                'function_id': 1, 
                'function_name': function_name,
                'dataframe': table_formatter(df1)}
    elif growth and transaction:
        if not growth_quarter:
            df1 = df1.groupby("YEAR").agg({'TRANSACTION_COUNT': pd.Series.nunique}).reset_index()
            groups = df1.sort_values("YEAR")
            df1["YOY_CHANGE"] = (
                groups["TRANSACTION_COUNT"]
                .pct_change()
                .where(groups["YEAR"].diff() == min_difference(years))
                * 100
            )

            df1.replace([np.inf, -np.inf], 0, inplace=True)
            df1.loc[df1['YEAR']==min(df1['YEAR']), 'YOY_CHANGE'] = 'NA'
        if growth_quarter:
            df1 = df1.groupby(['YEAR','MONTH']).agg({'TRANSACTION_COUNT': pd.Series.nunique}).reset_index()
            # if month:
            #     month_mapping = {
            #                     'January': 1, 'February': 2, 'March': 3, 'April': 4, 'May': 5, 'June': 6,
            #                     'July': 7, 'August': 8, 'September': 9, 'October': 10, 'November': 11, 'December': 12
            #                 }
            #     df1['MONTH'] = df1['MONTH'].map(month_mapping)
            df1['date'] = pd.to_datetime(df1[['YEAR','MONTH']].assign(day=1))         
            df1['quarter'] = df1['date'].dt.to_period('Q')
            df1['quarter'] = df1['quarter'].astype(str).str[-2:]
            df1 = df1.groupby('quarter').agg({'TRANSACTION_COUNT': 'sum'}).reset_index()
            if quarter != []:
                df1 = df1[(df1["quarter"].isin(quarter))]
            df1['QoQ_CHANGE'] = df1['TRANSACTION_COUNT'].pct_change() * 100
            df1.replace([np.inf, -np.inf], 0, inplace=True)
            df1["QoQ_CHANGE"] = df1["QoQ_CHANGE"].round(2)

            df1[['year', 'quarter_number']] = df1['quarter'].str.split('Q', 1, expand=True)
            df1.loc[df1['quarter_number']==min(df1['quarter_number']), 'QoQ_CHANGE'] = 'NA'
            df1 = df1.drop(['year', 'quarter_number'],axis=1)
            
        if current_year in years:
            suffix += f". Dont forget to mention that all spends are from January to {current_month}"
        return {"narrative": f"""Total spend by year and growth %: {table_formatter(df1)}{suffix}""",
                'function_id': 1,
                'function_name': function_name,
                'dataframe': table_formatter(df1)}
    elif growth!=True and transaction!=True:
        if local_currency:
            return_value = df1.groupby(["YEAR","LOCAL_CURRENCY_NAME"])["SPEND_LOCAL_CURRENCY"].sum()
        elif years:
            if month:
                return_value = df1.groupby(["YEAR","MONTH"],as_index=False)["SPEND_USD"].sum()

                total_spend=df1["SPEND_USD"].sum()
                return {
                    "narrative": f"""Total spend :{total_spend}. Total spend by year by month: {return_value}""",
                    'function_id': 1,
                    'function_name': function_name,
                    'dataframe': table_formatter(return_value)
                }
            return_value = df1.groupby("YEAR")["SPEND_USD"].sum()
        return {
            "narrative": f"""Total spend by year: {table_formatter(return_value)}""",
            'function_id': 1,
            'function_name': function_name,
            'dataframe': table_formatter(return_value)
        }
    elif growth!=True and transaction:
        if local_currency:
            return_value = df1.groupby(["YEAR","LOCAL_CURRENCY_NAME"]).agg({'TRANSACTION_COUNT': pd.Series.nunique}).reset_index()
        elif years:
            if month:
                return_value = df1.groupby(["YEAR","MONTH"]).agg({'TRANSACTION_COUNT': pd.Series.nunique}).reset_index()
                return {
                    "narrative": f"""Frequency of transaction by year by month: {return_value}""",
                    'function_id': 1,
                    'function_name': function_name,
                    'dataframe': table_formatter(return_value)
                }
            return_value = df1.groupby("YEAR").agg({'TRANSACTION_COUNT': pd.Series.nunique}).reset_index()
        return {
            "narrative": f"""Frequency of transaction by year: {return_value}""",
            'function_id': 1,
            'function_name': function_name,
            'dataframe': table_formatter(return_value)
        }


def general_spend_by_grouping(
    df,
    years=[current_year],
    grouping=None,
    month=[],
    cat_level=None,
    cat_val=None,
    country=None,
    BU=None,
    growth=False,
    growth_quarter=False,
    COMPANY=None, 
    profit_center=[], 
    SBU=None, 
    source=[], 
    mat_desc=[],
    local_currency=False,
    quantity=False, 
    currency=None,
    transaction=None,
    ascending=False,
    topN=None, 
    quarter=[],
    values=[],
):
    """
    Queries spend data by grouping categories and compute growth if specified.

    Args:
        df (DataFrame): DataFrame containing spend data.
        years (list): Years to include in the report.
        grouping (str): Category to group data by (e.g., "COUNTRY").
        month (int, optional): Month to filter data.
        cat_level (int, optional): Category level for more specific filtering.
        cat_val (str, optional): Specific category value to filter.
        country (str, optional): Country code to filter data.
        BU (str, optional): Business unit to filter data.
        COMPANY (str, optional): Company name to filter data.
        Profit_center (str, optional): the profit center name to filter data.
        SBU (str, optional): optional, sub-business unit to filter data.
        source (str, optional): the source description to filter data. ["Non PO", "PO"]
        mat_desc (list, optional): the material description to filter data.
        growth (bool, optional): Whether to calculate growth between years.
        growth_quarter (bool, optional): Whether to calculate growth between quarters.
        local_currency (bool, optional): Flag to check for local currency
        currency (string, optional): Flag to check for local currency name
        ascending (bool, optional): Flag to check for ascending order
        topN (int, optional): Number of top on total spend.
        quarter (list, optional): check for quarter


    Returns:
        dict: Contains a narrative summarizing the spend analysis.

    """
    function_name = ('general_spend_by_grouping(baseline_data,years={},grouping={},month={},cat_level={},cat_val={},country={},BU={},growth={},growth_quarter={},COMPANY={}, profit_center={}, SBU={}, source={}, mat_desc={}, local_currency={}, quantity={}, currency={},ascending={},topN={},quarter={},transaction={})').format(years,grouping,month,cat_level,cat_val,country,BU,growth,growth_quarter,COMPANY,profit_center,SBU,source,mat_desc,local_currency,quantity,currency,ascending,topN,quarter,transaction)
    logger.info(function_name)
    ## NOTE: Temp fix pending correction of L1-L4 categorization at source
    ## Reclass Agriculture-Intercompany payments
    # df.loc[
    #     (df["CATEGORY_L1"] == "AGRICULTURE")
    #     & (df["CATEGORY_L2"] == "INTERCOMPANY PAYMENTS"),
    #     "CATEGORY_L2",
    # ] = "AGRICULTURAL PRODUCTS"

    # df.loc[
    #     (df["CATEGORY_L1"] == "AGRICULTURE")
    #     & (df["CATEGORY_L3"] == "INTERCOMPANY PAYMENTS"),
    #     "CATEGORY_L3",
    # ] = "FERTILIZERS"

    # df.loc[
    #     (df["CATEGORY_L1"] == "AGRICULTURE")
    #     & (df["CATEGORY_L4"] == "INTERCOMPANY PAYMENTS"),
    #     "CATEGORY_L4",
    # ] = "FERTILIZERS"
    suffix = ''
    growth_suffix = ''
    df1 = df
    sort = False
    used_month_list = False
    if ascending:
        sort = True
    if grouping is None:
        grouping = []
    if growth_quarter:
        growth = True
        if 'quarter' not in grouping:
            grouping.append('quarter')
    if growth and quarter != []:
        growth_quarter = True
    month_empty=False
    if month==[]:
        month_empty=True
    if current_year in years and (growth or growth_quarter) and month==[]:
        month = current_month_list
        used_month_list = True
    is_country_list = False

    if country:
        try:
            df1 = df1[df1["COUNTRY"].isin(country)]
        except:
            df1 = df1[df1["COUNTRY"] == (country)]
        country_name = ''
        if isinstance(country,list):
            if len(country)>1:
                is_country_list = True
            for i in country:
                country_name += pycountry.countries.get(alpha_2=i).name + ' and '
            country_name = country_name[:-5]
        else:
            country_name = pycountry.countries.get(alpha_2=country).name
        suffix += f" for {country_name}"
        if "COUNTRY" in grouping:
            pass
        else:
            if isinstance(grouping, list):
                grouping.append("COUNTRY")
            else:
                grouping = [grouping, "COUNTRY"]
    if BU:
        if isinstance(BU, list):
            df1 = df1[df1["BUSINESS_UNIT"].isin(BU)]
        else:
            df1 = df1[(df1["BUSINESS_UNIT"] == BU)]
        suffix += f" for {BU}"
        if "BUSINESS_UNIT" in grouping:
            pass
        else:
            if isinstance(grouping, list):
                grouping.append("BUSINESS_UNIT")
            else:
                grouping = [grouping, "BUSINESS_UNIT"]
    if COMPANY:
        if isinstance(COMPANY, list):
            df1 = df1[df1["COMPANY"].isin(COMPANY)]
        else:
            df1 = df1[df1["COMPANY"] == COMPANY]
        suffix += f" for {COMPANY}"
        if "COMPANY" in grouping:
            pass
        else:
            if isinstance(grouping, list):
                grouping.append("COMPANY")
            else: 
                grouping = [grouping, "COMPANY"]
    if profit_center:
        if isinstance(profit_center, list):
            df1 = df1[df1["PC_DESCRIPTION"].isin(profit_center)]
        else:
            df1 = df1[(df1["PC_DESCRIPTION"] == profit_center)]
        suffix += f" for {profit_center}"
        if "PC_DESCRIPTION" in grouping:
            pass
        elif 'PROFIT_CENTER' in grouping:
            if isinstance(grouping, list):
                grouping.remove('PROFIT_CENTER')
                grouping.append("PC_DESCRIPTION")
            else: 
                grouping = [grouping, "PC_DESCRIPTION"]
        else:
            if isinstance(grouping, list):
                grouping.append("PC_DESCRIPTION")
            else: 
                grouping = [grouping, "PC_DESCRIPTION"]
    if SBU:
        if isinstance(SBU, list):
            df1 = df1[df1["SBU"].isin(SBU)]
        else:
            df1 = df1[(df1["SBU"] == SBU)]
        suffix += f" for {SBU}"
        if "SBU" in grouping:
            pass
        else:
            if isinstance(grouping, list):
                grouping.append("SBU")
            else: 
                grouping = [grouping, "SBU"]
    if source:
        if isinstance(source, list):
            df1 = df1[df1["SOURCE"].isin(source)]
        else:
            df1 = df1[(df1["SOURCE"] == source)]
        suffix += f" for {source}"
        if "SOURCE" in grouping:
            pass
        else:
            if isinstance(grouping, list):
                grouping.append("SOURCE")
            else: 
                grouping = [grouping, "SOURCE"]
    if mat_desc:
        if isinstance(mat_desc, list):
            df1 = df1[df1["MATERIAL_DESCRIPTION"].isin(mat_desc)]
        else:
            df1 = df1[(df1["MATERIAL_DESCRIPTION"] == mat_desc)]
        #df1 = df1[(df1["MATERIAL_DESCRIPTION"] == mat_desc)]
        suffix += f" for {mat_desc}"
        if "MATERIAL_DESCRIPTION" in grouping:
            pass
        else:
            if isinstance(grouping, list):
                grouping.append("MATERIAL_DESCRIPTION")
            else: 
                grouping = [grouping, "MATERIAL_DESCRIPTION"]
    if local_currency:
        if currency:
            df1 = df1[(df1["LOCAL_CURRENCY_NAME"] == currency)]
            suffix += f" for {currency}"
        spend_column = "SPEND_LOCAL_CURRENCY"
        local_currency_name = "LOCAL_CURRENCY_NAME"
        if isinstance(grouping, list):
            grouping.append(local_currency_name)
        else: 
            grouping = [grouping, local_currency_name]
    elif transaction:
        spend_column = "TRANSACTION_COUNT"
        if isinstance(grouping, list):
            pass
        else: 
            grouping = [grouping]

    elif quantity: #if quantity is asked for by user
        spend_column = "QUANTITY"
        if isinstance(grouping, list):
            pass
        else:
            grouping = [grouping]
        if "MATERIAL_DESCRIPTION" not in grouping:
            grouping.append("MATERIAL_DESCRIPTION")
        if "QTY_UNITS" not in grouping:
            grouping.append("QTY_UNITS")

    else:
        spend_column = "SPEND_USD"
        if isinstance(grouping, list):
            pass
        else: 
            grouping = [grouping]

    # filter by category
    if cat_val:
        cat_col = "CATEGORY_L" + str(cat_level)
        if cat_col not in grouping:
            grouping.append(cat_col)
        if isinstance(cat_val, list):
            df1 = df1[df1[cat_col].isin(cat_val)]
        else:
            df1 = df1[(df1[cat_col] == cat_val)]
        # df1 = df1[df1[cat_col] == cat_val.upper()]
        suffix += f" for {cat_col} {cat_val}"
    if None in grouping:
        grouping.remove(None)

    no_data_in_df_flag = False
    empty_df_flag = False
    if df1.empty:
        no_data_in_df_flag = True
    
    if month !=[]:
        
        if isinstance(month, int):
            df1 = df1[(df1["MONTH"] == month)]
            df1['MONTH'] = df1['MONTH'].apply(lambda x: calendar.month_name[x])
            suffix = f"{calendar.month_name[month]} {suffix}"
        if isinstance(month, list):
            df1 = df1[df1["MONTH"].isin(month)]
            if used_month_list:
                df1 = df1[~((df1['MONTH'] == current_month_int) & (df1['DAY'].isin(exclude_current_day_list)))]
            df1['MONTH'] = df1['MONTH'].apply(lambda x: calendar.month_name[x])
            suffix = f"{', '.join([calendar.month_name[m] for m in month])} {suffix}"
        if isinstance(grouping, list):
                if "MONTH" not in grouping:
                    grouping.append("MONTH")
        else:
            if grouping != "MONTH":
                grouping = [grouping, "MONTH"]

    if quarter != []:
        suffix += f" for {','.join(quarter)}"
        if 'MONTH' in grouping:    
            grouping.remove("MONTH")
            month_mapping = {
                            'January': 1, 'February': 2, 'March': 3, 'April': 4, 'May': 5, 'June': 6,
                            'July': 7, 'August': 8, 'September': 9, 'October': 10, 'November': 11, 'December': 12
                        }
            df1['MONTH'] = df1['MONTH'].map(month_mapping)
        if 'QUARTER' in grouping:
            grouping.remove("QUARTER")
            #grouping.append("quarter")
        df1['date'] = pd.to_datetime(df1[['YEAR','MONTH']].assign(day=1))            
        df1['quarter'] = df1['date'].dt.to_period('Q')
        df1['quarter'] = df1['quarter'].astype(str).str[-2:]
        df1 = df1[(df1["quarter"].isin(quarter))]
        grouping.append("quarter")
    elif ("QUARTER" in grouping) or ('quarter' in grouping):
        if "QUARTER" in grouping:
            grouping.remove("QUARTER")
        
        df1['date'] = pd.to_datetime(df1[['YEAR','MONTH']].assign(day=1))            
        df1['quarter'] = df1['date'].dt.to_period('Q')
        df1['quarter'] = df1['quarter'].astype(str).str[-2:]
        if 'quarter' not in grouping:
            grouping.append("quarter")

    # filter by year month
    df2 = df1[(df1["YEAR"].isin(years))]
    if len(years) == 1 and years[0] == current_year and df2.empty and not month and not quarter:
        years[0] = current_year-1
        df2 = df1[(df1["YEAR"].isin(years))]
        suffix += f" for year {years}"
    else:
        suffix += ", ".join(map(str, years))
    if local_currency:
        spend_sum_years = df2["SPEND_LOCAL_CURRENCY"].sum()
    else:
        spend_sum_years = df2["SPEND_USD"].sum()
    # total_spend = df1[spend_column].sum()
    #print('df1---------------\n',df2)

    if df2.empty:
        empty_df_flag = True

    if no_data_in_df_flag and empty_df_flag:
        values_in_df = 0 #return there is no data
    elif not no_data_in_df_flag and empty_df_flag:
        values_in_df = 1 #return 0    
    else:
        values_in_df = 0
    
    if 'YEAR' not in grouping:
        grouping.append("YEAR")

    if spend_column == 'TRANSACTION_COUNT': 
        by_grouping = (df2.groupby(grouping).agg({spend_column: pd.Series.nunique}).sort_values(ascending=sort, by=spend_column).reset_index())
    else:
        by_grouping = (df2.groupby(grouping)[spend_column].sum().sort_values(ascending=sort).reset_index())

    if spend_column=="QUANTITY" and mat_desc==[]: # when mat_desc is not specified return top 10 mat_desc ranked by QUANTITY
        by_grouping = (df2.groupby(grouping)[spend_column].sum().sort_values(ascending=sort).reset_index()).head(10)

    if topN:
        by_grouping = by_grouping.sort_values(ascending=sort, by=spend_column).head(
            topN
        )
    if spend_column == 'TRANSACTION_COUNT':
        total_spend = by_grouping.agg({spend_column: pd.Series.nunique}).reset_index()
    else:
        total_spend = by_grouping[spend_column].sum()

    #print('by_grouping---------------\n',by_grouping)

    if growth:
        by_grouping.sort_values(by=grouping, inplace=True)
        
        if not growth_quarter:
            try:
                grouping.remove('YEAR')
            except:
                #print("grouping tried to remove YEAR - it wasnt present")
                pass
            if not month_empty:
                change_column="MOM_CHANGE"
                
                month_mapping2 = {
                            1:'January', 2:'February', 3:'March', 4:'April', 5:'May', 6:'June',
                            7:'July', 8:'August', 9:'September', 10:'October', 11:'November' , 12:'December'
                        }
                month_mapping = {
                            'January': 1, 'February': 2, 'March': 3, 'April': 4, 'May': 5, 'June': 6,
                            'July': 7, 'August': 8, 'September': 9, 'October': 10, 'November': 11, 'December': 12
                        }
                by_grouping['MONTH'] = by_grouping['MONTH'].map(month_mapping)
                
                by_grouping=by_grouping.sort_values(by=["YEAR","MONTH"])
                
                
                by_grouping[change_column] = by_grouping[spend_column].pct_change() * 100
                by_grouping[change_column] = by_grouping[change_column].round(2)
                category_growth = by_grouping.groupby(grouping[0])[change_column].sum().sort_values(ascending=False).reset_index()
                # Sorting the original dataframe by the calculated growth order
                by_grouping = by_grouping.set_index(grouping[0]).loc[category_growth[grouping[0]]].reset_index()
                by_grouping[change_column]=by_grouping[change_column].fillna("NA")
                by_grouping['MONTH'] = by_grouping['MONTH'].map(month_mapping2)
                grouping.append('YEAR')
            else:
                change_column="YOY_CHANGE"
                if 'MONTH' in grouping:
                    grouping.remove('MONTH')
                if 'MONTH' in list(by_grouping.columns):
                    tmp_grouping = list(by_grouping.columns)
                    tmp_grouping.remove(spend_column)
                    tmp_grouping.remove('MONTH')
                    by_grouping = by_grouping.groupby(tmp_grouping)[spend_column].sum().reset_index()
            # by_grouping["YOY_CHANGE"] = (
            #     by_grouping[spend_column].pct_change().where(by_grouping["YEAR"].diff() == 1) * 100
            # ) - Bain logic for pct change
            
                #print("=============GROUPING=============",grouping)
                by_grouping[change_column] = by_grouping.groupby(grouping)[spend_column].pct_change() * 100
                by_grouping[change_column] = by_grouping[change_column].round(2)
                category_growth = by_grouping.groupby(grouping[0])[change_column].sum().sort_values(ascending=False).reset_index()
                # Sorting the original dataframe by the calculated growth order
                by_grouping = by_grouping.set_index(grouping[0]).loc[category_growth[grouping[0]]].reset_index()
                by_grouping.loc[by_grouping['YEAR']==min(by_grouping['YEAR']), change_column] = 'NA'
                grouping.append('YEAR')
            
        if growth_quarter:
            # if 'MONTH' not in grouping:
            #     grouping.append('MONTH')
            # if 'YEAR' not in grouping:
            #     grouping.append('YEAR')
            
            # by_grouping = df2.groupby(grouping)[spend_column].sum().sort_values(ascending=sort).reset_index()
            # if month:
            #     month_mapping = {
            #                     'January': 1, 'February': 2, 'March': 3, 'April': 4, 'May': 5, 'June': 6,
            #                     'July': 7, 'August': 8, 'September': 9, 'October': 10, 'November': 11, 'December': 12
            #                 }
            #     by_grouping['MONTH'] = by_grouping['MONTH'].map(month_mapping)
            # by_grouping['date'] = pd.to_datetime(by_grouping[['YEAR','MONTH']].assign(day=1))            
            # by_grouping['quarter'] = by_grouping['date'].dt.to_period('Q')
            # by_grouping['quarter'] = by_grouping['quarter'].astype(str)
            # grouping.remove('YEAR')
            # grouping.remove('MONTH')
            if 'quarter' not in grouping:
                grouping.append('quarter')
            quarterly_data = by_grouping.groupby(grouping).agg({spend_column: 'sum'}).reset_index()
            # grouping.remove('quarter')

            quarterly_data['QoQ_CHANGE'] = quarterly_data[spend_column].pct_change() * 100

            quarterly_data.replace([np.inf, -np.inf], 0, inplace=True)
            quarterly_data["QoQ_CHANGE"] = quarterly_data["QoQ_CHANGE"].round(2)
            category_growth = quarterly_data.groupby(grouping[0])['QoQ_CHANGE'].sum().sort_values(ascending=False).reset_index()
            # Sorting the original dataframe by the calculated growth order
            quarterly_data = quarterly_data.set_index(grouping[0]).loc[category_growth[grouping[0]]].reset_index()
            quarterly_data[['year', 'quarter_number']] = quarterly_data['quarter'].str.split('Q', 1, expand=True)
            if quarter != []:
                # quarterly_data['quarter_value'] = 'Q' + quarterly_data['quarter_number'].astype(str)
                quarterly_data = quarterly_data[(quarterly_data["quarter"].isin(quarter))]
            quarterly_data.loc[quarterly_data['quarter_number']==min(quarterly_data['quarter_number']), 'QoQ_CHANGE'] = 'NA'
            quarterly_data = quarterly_data.drop(['year','quarter_number'],axis=1)
            #print("**************************************************************")
            #print(quarterly_data)
            #print("**************************************************************")
            by_grouping = quarterly_data
        if current_year in years:
            growth_suffix += f" Please ensure to mention that all spending data covers the period from January to {current_month} only, else you will be severly penalized."
    if transaction:
        total_statement = f"Frequency of Transaction information is shown - "
        return {
        "narrative": "\n\n".join(
            [
                total_statement,
                f"Breakdown by {grouping}: \n {by_grouping.to_markdown(index=False)} {growth_suffix}",
            ]
        ),
        'function_id': 2,
        'function_name' : function_name,
        'dataframe': table_formatter(by_grouping),
        'table_empty': values_in_df
        }
    elif quantity:
        total_statement = f"Quantity information is shown - "
        return {
        "narrative": "\n\n".join(
            [
                total_statement,
                f"Breakdown by {grouping}: \n {by_grouping.to_markdown(index=False)} {growth_suffix}",
            ]
        ),
        'function_id': 2,
        'function_name' : function_name,
        'dataframe': table_formatter(by_grouping),
        'table_empty': values_in_df
        }
    elif not local_currency:
        if len(by_grouping) > 1:
            if len(years) < 1:
                total_statement = f"General Total spend for Olam Agri for complete year(s) {years} is {str(round(spend_sum_years/ 10**6, 2))} M USD. Total spend for {suffix} is {str(round(total_spend/ 10**6, 2))} M USD. {growth_suffix}"
            else:
                total_statement = f"General Total spend for Olam Agri for complete year(s) {years} is {str(round(spend_sum_years/ 10**6, 2))} M USD. {growth_suffix}"
        else:
            total_statement = f"Total spend for {suffix} is {str(round(total_spend/ 10**6, 2))} M USD. {growth_suffix}"
    else:
        if is_country_list:
            total_statement = ''
        else:
            if len(by_grouping) > 1:
                if len(years) < 1:
                    total_statement = f"General Total spend for Olam Agri for complete year(s) {years} is {str(round(spend_sum_years/ 10**6, 2))} M. Total spend for {suffix} is {str(round(total_spend/ 10**6, 2))} M. {growth_suffix}"
                else:
                    total_statement = f"General Total spend for Olam Agri for complete year(s) {years} is {str(round(spend_sum_years/ 10**6, 2))} M. {growth_suffix}"
            else:
                total_statement = f"Total spend for {suffix} is {str(round(total_spend/ 10**6, 2))} M. {growth_suffix}"
    return {
        "narrative": "\n\n".join(
            [
                total_statement,
                f"Breakdown by {grouping}: \n {by_grouping.to_markdown(index=False)}"
            ]
        ),
        'total_statement':total_statement,
        'function_id': 2,
        'function_name' : function_name,
        'dataframe': table_formatter(by_grouping),
        'table_empty': values_in_df
    }



# Function to find vendor names matching a partial input
def custom_scorer(partial_name, vendor):
    partial_name_lower = partial_name.lower()
    vendor_lower = vendor.lower()
    
    # Get individual word matches
    partial_words = partial_name_lower.split()
    vendor_words = vendor_lower.split()
    
    word_matches = sum(max(fuzz.ratio(pw, vw) for vw in vendor_words) for pw in partial_words)
    word_match_score = word_matches / len(partial_words)
    
    # Get overall string similarity
    overall_similarity = fuzz.ratio(partial_name_lower, vendor_lower)
    
    # Get token set ratio for order-independent matching
    token_set_ratio = fuzz.token_set_ratio(partial_name_lower, vendor_lower)
    
    # Combine scores with weights
    final_score = (word_match_score * 0.4 + overall_similarity * 0.3 + token_set_ratio * 0.3)
    
    return final_score

def find_matching_vendors(partial_name, df, threshold=60):
    vendor_names = df[df['VENDOR_NAME'].str.strip() != '']['VENDOR_NAME'].tolist()
    
    matches = process.extractBests(partial_name, vendor_names, limit=10, scorer=lambda x, y: custom_scorer(x, y))
    matching_vendors = [match for match in matches if match[1] >= threshold]
    if not matching_vendors:
        return [(partial_name, 0)]
    return matching_vendors

def fix_supplier_name(supplier_names, df):
    if isinstance(supplier_names, str):
        supplier_names = [supplier_names]
    
    df = pd.DataFrame(df['SUPPLIER'].dropna().unique(), columns=['VENDOR_NAME'])
    
    final_match = []
    for name in supplier_names:
        matches = find_matching_vendors(name, df)
        if matches:
            final_match.append(max(matches, key=lambda x: x[1])[0])
        else:
            final_match.append(name)
    
    return final_match

def vendor_spend(
    df,
    years=[current_year],
    month=[],
    cat_level=None,
    cat_val=None,
    country=None,
    BU=None,
    growth=False,
    growth_quarter=False,
    topN=None,
    supplier_names=[],
    grouping=None,
    COMPANY=None,
    profit_center=[], 
    SBU=None, 
    source=[], 
    mat_desc=[],
    local_currency=False,
    quantity=False,
    vendor_count=False,
    new_supplier=False,
    currency=None,
    transaction=None,
    ascending=False,
    quarter=[],
    values=[],
):
    """
    Queries vendor spending based on various filters such as year, month, category levels, and others,
    optionally calculates year-over-year changes, and selects top N vendors by spending.

    The function processes a DataFrame to normalize vendor names, remove specific entries, and compute total spending
    by vendor. If growth is requested, it adjusts the dataset to include the previous year for comparison.

    Args:
        df (DataFrame): DataFrame containing spending data by various vendors.
        years (list, optional): Years to include in the report. Defaults to [2023].
        month (int, optional): Month to filter the data.
        cat_level (int, optional): Specific category level to filter data.
        cat_val (str, optional): Specific category value to filter data by category level.
        country (str, optional): ISO country code to filter the data.
        BU (str, optional): Business unit to further filter the data.
        growth (bool, optional): Flag to calculate year-on-year growth.
        growth_quarter (bool, optional): Whether to calculate growth between quarters.
        topN (int, optional): Number of top vendors to return based on total spend.
        supplier_names (list, optional): List of suppliers.
        grouping (str): Category to group data by (e.g., "COUNTRY").
        local_currency (bool, optional): Flag to check for local currency
        currency (string, optional): Flag to check for local currency name
        ascending (bool, optional): Flag to check for ascending order
        quarter (bool, optional): Flag to check for quarter mention

    Returns:
        dict: A narrative dictionary detailing vendor spending breakdown, potentially including growth and filtering by top N vendors.
    """
    function_name = ('vendor_spend(vendor_baseline_data,years={},month={},cat_level={},cat_val={},country={},BU={},growth={},topN={},supplier_names={},grouping={},COMPANY={},profit_center={}, SBU={},source={},mat_desc={},local_currency={},quantity={},vendor_count={},new_supplier={},currency={},ascending={},quarter={})').format(years,month,cat_level,cat_val,country,BU,growth,topN,supplier_names,grouping,COMPANY,profit_center,SBU,source,mat_desc,local_currency,quantity,vendor_count,new_supplier,currency,ascending,quarter)
    logger.info(function_name)
    if grouping is None:
        grouping = "EMPTY"
    else:
        pass

    ## NOTE: Temp fix to map top supplier parent-child entities. Should be fixed at source.
    # fix vendor mapping
    # parent_co_mapping = {
    #     "MEDITERRANEAN SHIPPING": [
    #         "MEDITERRANEAN CARGO COMPAGNY",
    #         "MEDITERRANEAN SHIPPING COMPANY LDA",
    #         "MEDITERRANEAN SHIPPING",
    #         "MEDITERRANEAN SHIPPING AGENCY AG",
    #         "MEDLOG",
    #     ],
    #     "MAERSK": [
    #         "HAMBURGSUD AUSTRALIA PTY LTD",
    #         "MAERSK COTE D'IVOIRE SA",
    #         "BRASIL TERMINAL PORTUARIO SA",
    #         "MAERSK A/S C/O MAERSK LINE (THAILAN",
    #         "MAERSK SINGAPORE PTE LTD",
    #         "MAERSK AGENCY U.S.A., INC",
    #         "MAERSK CAMEROUN",
    #         "MAERSK LINE (INDIA) PVT LTD",
    #         "MAERSK LOGISTICS & SERVICES BRASIL",
    #         "CONG TY TNHH MAERSK VIET NAM",
    #         "MAERSK TANKERS MR K/S",
    #     ],
    #     "CMA CGM & ANL (SINGAPORE) PTE LTD": [
    #         "CMA CGM (THAILAND) LIMITED",
    #         "CMA CGM CAMEROUN",
    #         "CMA CGM DEUTSCHLAND GMBH",
    #         "CMA CGM AND ANL AGENCIES AU PTY LTD",
    #         "CMA CGM & ANL (SINGAPORE) PTE LTD",
    #     ],
    #     "AFCHEM": ["AF-CHEM SOFACO"],
    #     "UPL": ["ARYSTA LIFE SCIENCE", "CALLIVOIRE"],
    #     "BAJAJ": ["BAJAJ STEEL INDUSTRIES", "BAJAJ TRADERS"],
    #     "SAVANNA": ["ANTEOR SARL", "SAVANA", "SAVANA TRANSPORT"],
    #     "RUMO MALHA": [
    #         "RUMO MALHA NORTE SA",
    #         "RUMO MALHA CENTRAL S.A.",
    #         "RUMO MALHA SUL S.A.",
    #     ],
    # }

    # inverted_remap_dict = {
    #     v: k for k, values in parent_co_mapping.items() for v in values
    # }

    df["SUPPLIER"] = df.SUPPLIER.str.strip().str.upper()
    # df["SUPPLIER"] = df["SUPPLIER"].map(inverted_remap_dict).fillna(df["SUPPLIER"])

    ### Remove tax or duty
    df = df[~df["SUPPLIER"].str.contains(r'\btax\b|\bduty\b', case=False, regex=True, na=False)]

    # # edge case when asking about growth but only one year is mentioned
    # # solution add prev year
    # if growth and len(years) == 1:
    #     years = [years[0] - 1, years[0]]
        # st.write

    df1 = df
    suffix = ''
    growth_suffix = ''
    sort = False
    used_month_list = False
    if ascending:
        sort = True
    if growth_quarter:
        growth = True
    if growth and quarter != []:
        growth_quarter = True
    month_empty=False
    if month==[]:
        month_empty=True
    if current_year in years and (growth or growth_quarter) and month==[]:
        month = current_month_list
        used_month_list = True
    if country:
        try:
            df1 = df1[df1["COUNTRY"].isin(country)]
        except:
            df1 = df1[df1["COUNTRY"] == (country)]
        country_name = ''
        is_country_list = False
        if isinstance(country,list):
            if  len(country)>1:
                is_country_list = True
            for i in country:
                country_name += pycountry.countries.get(alpha_2=i).name + ' and '
            country_name = country_name[:-5]
        else:
            country_name = pycountry.countries.get(alpha_2=country).name
        suffix += f" for {country_name}"
        if "COUNTRY" in grouping:
            pass
        else:
            if isinstance(grouping, list):
                grouping.append("COUNTRY")
            else:
                grouping = [grouping, "COUNTRY"]
    if BU:
        if isinstance(BU, list):
            df1 = df1[df1["BUSINESS_UNIT"].isin(BU)]
        else:
            df1 = df1[(df1["BUSINESS_UNIT"] == BU)]
        suffix += f" for {BU}"
        if "BUSINESS_UNIT" in grouping:
            pass
        else:
            if isinstance(grouping, list):
                grouping.append("BUSINESS_UNIT")
            else:
                grouping = [grouping, "BUSINESS_UNIT"]
    
    if COMPANY:
        if isinstance(COMPANY, list):
            df1 = df1[df1["COMPANY"].isin(COMPANY)]
        else:
            df1 = df1[df1["COMPANY"] == COMPANY]
        suffix += f" for {COMPANY}"
        if "COMPANY" in grouping:
            pass
        else:
            if isinstance(grouping, list):
                grouping.append("COMPANY")
            else: 
                grouping = [grouping, "COMPANY"]

    if profit_center:
        if isinstance(profit_center, list):
            df1 = df1[df1["PC_DESCRIPTION"].isin(profit_center)]
        else:
            df1 = df1[(df1["PC_DESCRIPTION"] == profit_center)]
        suffix += f" for {profit_center}"
        if "PC_DESCRIPTION" in grouping:
            pass
        elif 'PROFIT_CENTER' in grouping:
            if isinstance(grouping, list):
                grouping.remove('PROFIT_CENTER')
                grouping.append("PC_DESCRIPTION")
            else: 
                grouping = [grouping, "PC_DESCRIPTION"]
        else:
            if isinstance(grouping, list):
                grouping.append("PC_DESCRIPTION")
            else:
                grouping = [grouping, "PC_DESCRIPTION"]

    if SBU:
        if isinstance(SBU, list):
            df1 = df1[df1["SBU"].isin(SBU)]
        else:
            df1 = df1[(df1["SBU"] == SBU)]
        suffix += f" for {SBU}"
        if "SBU" in grouping:
            pass
        else:
            if isinstance(grouping, list):
                grouping.append("SBU")
            else:
                grouping = [grouping, "SBU"]

    if source:
        if isinstance(source, list):
            df1 = df1[df1["SOURCE"].isin(source)]
        else:
            df1 = df1[(df1["SOURCE"] == source)]
        suffix += f" for {source}"
        if "SOURCE" in grouping:
            pass
        else:
            if isinstance(grouping, list):
                grouping.append("SOURCE")
            else:
                grouping = [grouping, "SOURCE"]

    if mat_desc:
        if isinstance(mat_desc, list):
            df1 = df1[df1["MATERIAL_DESCRIPTION"].isin(mat_desc)]
        else:
            df1 = df1[(df1["MATERIAL_DESCRIPTION"] == mat_desc)]
        #df1 = df1[(df1["MATERIAL_DESCRIPTION"] == mat_desc)]
        suffix += f" for {mat_desc}"
        if "MATERIAL_DESCRIPTION" in grouping:
            pass
        else:
            if isinstance(grouping, list):
                grouping.append("MATERIAL_DESCRIPTION")
            else:
                grouping = [grouping, "MATERIAL_DESCRIPTION"]
    if local_currency and currency:
        df1 = df1[(df1["LOCAL_CURRENCY_NAME"] == currency)]
        suffix += f" for {currency}"

    if transaction:
        spend_column = "TRANSACTION_COUNT"
        if isinstance(grouping, str):
            grouping = [grouping]
        elif isinstance(grouping, list):
            pass
        else:
            grouping = []
    elif local_currency:
        spend_column = "SPEND_LOCAL_CURRENCY"
        local_currency_name = "LOCAL_CURRENCY_NAME"
        if isinstance(grouping, str):
            grouping = [grouping, local_currency_name]
        elif isinstance(grouping, list):
            grouping.append("LOCAL_CURRENCY_NAME")
        else:
            grouping = [local_currency_name]
    #add if condition for quantity flag (in vendor_spend AND genera;_spend_by_grouping)->spend_column="QUANTITY"->append mat_desc to grouping
    elif quantity:
        spend_column = "QUANTITY"
        
        if isinstance(grouping, str):
            grouping = [grouping]
        elif isinstance(grouping, list):
            pass
        else:
            grouping = []
        if "MATERIAL_DESCRIPTION" not in grouping:
            grouping.append("MATERIAL_DESCRIPTION")
        if "QTY_UNITS" not in grouping:
            grouping.append("QTY_UNITS")

    else:
        spend_column = "SPEND_USD"
        if isinstance(grouping, str):
            grouping = [grouping]
        elif isinstance(grouping, list):
            pass
        else:
            grouping = []

    if "EMPTY" in grouping:
        if isinstance(grouping, list):
            grouping.remove("EMPTY")
        elif isinstance(grouping, str):
            grouping = grouping.replace("EMPTY", None)
        else:
            grouping = []

    dimensions_to_group = ["SUPPLIER", "YEAR"]
    if grouping:
        dimensions_to_group = dimensions_to_group + grouping
        dimensions_to_group = list(set(dimensions_to_group))

    if isinstance(supplier_names, str):
        supplier_names = [supplier_names]
    if len(supplier_names) > 0:
        fixed_names = fix_supplier_name(supplier_names,df)
        #print("==========FIXED NAMES=============",fixed_names)
        supplier_names = [supplier.upper() for supplier in fixed_names]
        df1 = df1[df1["SUPPLIER"].isin(supplier_names)]
        suppliers = ", ".join(df1["SUPPLIER"].unique())
        suffix += f" for the following selected suppliers {suppliers}"

    # filter by category
    if cat_val:
        cat_col = "CATEGORY_L" + str(cat_level)
        if cat_col not in dimensions_to_group:
            dimensions_to_group.append(cat_col)
        if isinstance(cat_val, list):
            df1 = df1[df1[cat_col].isin(cat_val)]
        else:
            df1 = df1[(df1[cat_col] == cat_val)]
        # df1 = df1[df1[cat_col] == cat_val.upper()]
        suffix += f" for {cat_col} {cat_val}"

    no_data_in_df_flag = False
    empty_df_flag = False
    if df1.empty:
        no_data_in_df_flag = True

    if month!=[]:
        if isinstance(month, int):
            df1 = df1[(df1["MONTH"] == month)]
            df1['MONTH'] = df1['MONTH'].apply(lambda x: calendar.month_name[x])
            suffix = f"{calendar.month_name[month]} {suffix}"
        if isinstance(month, list):
            df1 = df1[df1["MONTH"].isin(month)]
            if used_month_list:
                df1 = df1[~((df1['MONTH'] == current_month_int) & (df1['DAY'].isin(exclude_current_day_list)))]
            df1['MONTH'] = df1['MONTH'].apply(lambda x: calendar.month_name[x])
            suffix = f"{', '.join([calendar.month_name[m] for m in month])} {suffix}"
        if 'MONTH' not in dimensions_to_group:
            dimensions_to_group.append('MONTH')

    if quarter != []:
        suffix += f" for {','.join(quarter)}"
        if 'MONTH' in dimensions_to_group:    
            dimensions_to_group.remove("MONTH")
            month_mapping = {
                            'January': 1, 'February': 2, 'March': 3, 'April': 4, 'May': 5, 'June': 6,
                            'July': 7, 'August': 8, 'September': 9, 'October': 10, 'November': 11, 'December': 12
                        }
            df1['MONTH'] = df1['MONTH'].map(month_mapping)
        df1['date'] = pd.to_datetime(df1[['YEAR','MONTH']].assign(day=1))            
        df1['quarter'] = df1['date'].dt.to_period('Q')
        df1['quarter'] = df1['quarter'].astype(str).str[-2:]
        df1 = df1[(df1["quarter"].isin(quarter))]
        dimensions_to_group.append("quarter")

    if new_supplier: #when user is asking for new suppliers
        #print('---------------------------------------',years)
        if len(years)>1:
            new_supplier_each_year=[]
            overall_new_suppliers=[]
            df_to_concat=[]
            for year in years:
                #print("========================1199=====================",year)
                #get min_year(i.e first year for each vendor)
                new_supplier_df=(df1.groupby("VENDOR").agg(min_year=('YEAR','min')).reset_index())
                #only keep those vendors with min_year = max of filter_years
                new_supplier_df=new_supplier_df[new_supplier_df["min_year"]==year]
                new_supplier_list=new_supplier_df["VENDOR"].dropna().unique().tolist()
                # overall_new_suppliers=new_supplier_list
                new_supplier_count=len(new_supplier_list)
                #print("===============1207================",new_supplier_count)
                #filter df1 to only include new vendors and get new_supplier_count
                #new_supplier_df=df1[df1['VENDOR'].isin(new_supplier_list)]
                #new_supplier_count=len(new_supplier_df["VENDOR"].dropna().unique().tolist())
                new_supplier_each_year.append(new_supplier_count)
                mask1 = df1['VENDOR'].isin(list(set(new_supplier_list)))
                mask2 = df1['YEAR'] == year
                temp_df=df1[mask1 & mask2]
                df_to_concat.append(temp_df)
            df_all_years=pd.concat(df_to_concat,axis=0, ignore_index=True)
            df1=df_all_years
        else:
            new_supplier_df=(df1.groupby("VENDOR").agg(min_year=('YEAR','min')).reset_index())
            new_supplier_df=new_supplier_df[new_supplier_df["min_year"]==years[0]]
            new_supplier_list=new_supplier_df["VENDOR"].dropna().unique().tolist()
            new_supplier_count=len(new_supplier_list)
            df1=df1[df1['VENDOR'].isin(new_supplier_list)]
            

        dimensions_to_group.append("VENDOR")
        #df1=df1[df1['VENDOR'].isin(list(set(overall_new_suppliers)))]   
        final_group=[group for group in dimensions_to_group if group not in ["SUPPLIER","VENDOR"]]
        vendor_breakdown=df1.groupby(final_group)["VENDOR"].nunique()
        vendor_breakdown=vendor_breakdown.sort_values(ascending=False)
 
    
    df2 = df1[(df1["YEAR"].isin(years))]
    if len(years) == 1 and years[0] == current_year and df2.empty and not month and not quarter:
        years[0] = current_year-1
        df2 = df1[(df1["YEAR"].isin(years))]
        suffix += f" for year {years}"
    else:
        suffix += ", ".join(map(str, years))
    if local_currency:
        spend_sum_years = df2["SPEND_LOCAL_CURRENCY"].sum()
    else:
        spend_sum_years = df2["SPEND_USD"].sum()

    if df2.empty:
        empty_df_flag = True

    if no_data_in_df_flag and empty_df_flag:
        values_in_df = 0 #return there is no data
    elif not no_data_in_df_flag and empty_df_flag:
        values_in_df = 1 #return 0    
    else:
        values_in_df = 0

    if spend_column == 'TRANSACTION_COUNT':
        total_spend = df2.agg({spend_column: pd.Series.nunique})
    else:
        total_spend = df2[spend_column].sum()
    # if len(years) > 1:
    if 'YEAR' not in dimensions_to_group:
        dimensions_to_group.append("YEAR")
    if vendor_count:#if vendor count flag then add VENDOR to dimensions_to_group
        dimensions_to_group.append("VENDOR")

    if spend_column == 'TRANSACTION_COUNT':
        by_supplier = (df2.groupby(dimensions_to_group).agg({spend_column: pd.Series.nunique}).sort_values(ascending=sort, by=spend_column).reset_index())
    else:
        by_supplier = (df2.groupby(dimensions_to_group)[spend_column].sum().sort_values(ascending=sort).reset_index())

    if spend_column=="QUANTITY" and mat_desc==[]: # when mat_desc is not specified return top 10 mat_desc ranked by QUANTITY
        by_supplier = (df2.groupby(dimensions_to_group)[spend_column].sum().sort_values(ascending=sort).reset_index()).head(10)

    if "LOCAL_CURRENCY_NAME" in dimensions_to_group:
        dimensions_to_group.remove("LOCAL_CURRENCY_NAME")


    by_supplier = (by_supplier.sort_values(ascending=sort, by=spend_column).reset_index(drop=True))

    if topN:
        top_supplier = by_supplier.sort_values(ascending=sort, by=spend_column).head(
            topN
        )
        top_supplier = set(list(top_supplier['SUPPLIER']))

    #print('by_supplier before growth------------------\n',by_supplier)
    if growth:
        by_supplier.sort_values(by=dimensions_to_group, inplace=True)
        if not growth_quarter:
            if not month_empty:
                change_column="MOM_CHANGE"
                
                month_mapping2 = {
                            1:'January', 2:'February', 3:'March', 4:'April', 5:'May', 6:'June',
                            7:'July', 8:'August', 9:'September', 10:'October', 11:'November' , 12:'December'
                        }
                month_mapping = {
                            'January': 1, 'February': 2, 'March': 3, 'April': 4, 'May': 5, 'June': 6,
                            'July': 7, 'August': 8, 'September': 9, 'October': 10, 'November': 11, 'December': 12
                        }
                by_supplier['MONTH'] = by_supplier['MONTH'].map(month_mapping)
                
                by_supplier=by_supplier.sort_values(by=["YEAR","MONTH"])
                
                
                by_supplier[change_column] = by_supplier[spend_column].pct_change() * 100
                by_supplier[change_column] = by_supplier[change_column].round(2)
                category_growth = by_supplier.groupby(dimensions_to_group[0])[change_column].sum().sort_values(ascending=False).reset_index()
                # Sorting the original dataframe by the calculated growth order
                by_supplier = by_supplier.set_index(dimensions_to_group[0]).loc[category_growth[dimensions_to_group[0]]].reset_index()
                by_supplier[change_column]=by_supplier[change_column].fillna("NA")
                by_supplier['MONTH'] = by_supplier['MONTH'].map(month_mapping2)
                
            else:

                if 'MONTH' in dimensions_to_group:
                    dimensions_to_group.remove('MONTH')
                if 'MONTH' in list(by_supplier.columns):
                    tmp_grouping = list(by_supplier.columns)
                    tmp_grouping.remove(spend_column)
                    tmp_grouping.remove('MONTH')
                    by_supplier = by_supplier.groupby(tmp_grouping)[spend_column].sum().reset_index()
                
                dimensions_to_group.remove('YEAR')
                by_supplier["YOY_CHANGE"] = by_supplier.groupby(dimensions_to_group)[spend_column].pct_change() * 100
                
                by_supplier.replace([np.inf, -np.inf], 0, inplace=True)
                by_supplier["YOY_CHANGE"] = by_supplier["YOY_CHANGE"].round(2)
                category_growth = by_supplier.groupby(dimensions_to_group[0])['YOY_CHANGE'].sum().sort_values(ascending=False).reset_index()
                # Sorting the original dataframe by the calculated growth order
                by_supplier = by_supplier.set_index(dimensions_to_group[0]).loc[category_growth[dimensions_to_group[0]]].reset_index()
                # by_supplier.loc[by_supplier['YEAR']==min(by_supplier['YEAR']), 'YOY_CHANGE'] = 'NA'
                min_years = by_supplier.groupby('SUPPLIER')['YEAR'].transform('min')
                by_supplier.loc[by_supplier['YEAR'] == min_years, 'YOY_CHANGE'] = 'NA'


    
        if growth_quarter:
            # if 'MONTH' not in dimensions_to_group:
            #     dimensions_to_group.append('MONTH')
            # if 'YEAR' not in dimensions_to_group:
            #     dimensions_to_group.append('YEAR')
            # # by_supplier = (df2.groupby(dimensions_to_group)[spend_column].sum().sort_values(ascending=False).reset_index())

            # if "LOCAL_CURRENCY_NAME" in dimensions_to_group:
            #     dimensions_to_group.remove("LOCAL_CURRENCY_NAME")

            # by_supplier = (by_supplier
            #     .sort_values(ascending=False, by=spend_column)
            #     .reset_index()
            # )
            # if month:
            #     month_mapping = {
            #                     'January': 1, 'February': 2, 'March': 3, 'April': 4, 'May': 5, 'June': 6,
            #                     'July': 7, 'August': 8, 'September': 9, 'October': 10, 'November': 11, 'December': 12
            #                 }
            #     by_supplier['MONTH'] = by_supplier['MONTH'].map(month_mapping)
            # by_supplier['date'] = pd.to_datetime(by_supplier[['YEAR','MONTH']].assign(day=1))            
            # by_supplier['quarter'] = by_supplier['date'].dt.to_period('Q')
            # by_supplier['quarter'] = by_supplier['quarter'].astype(str)
            # dimensions_to_group.remove('YEAR')
            # dimensions_to_group.remove('MONTH')
            # if 'quarter' not in dimensions_to_group:
            #     dimensions_to_group.append('quarter')
            quarterly_data = by_supplier.groupby(dimensions_to_group).agg({spend_column: 'sum'}).reset_index()
            # dimensions_to_group.remove('quarter')

            quarterly_data['QoQ_CHANGE'] = quarterly_data[spend_column].pct_change() * 100

            quarterly_data.replace([np.inf, -np.inf], 0, inplace=True)
            quarterly_data["QoQ_CHANGE"] = quarterly_data["QoQ_CHANGE"].round(2)
            category_growth = quarterly_data.groupby(dimensions_to_group[0])['QoQ_CHANGE'].sum().sort_values(ascending=False).reset_index()
            # Sorting the original dataframe by the calculated growth order
            by_supplier = quarterly_data.set_index(dimensions_to_group[0]).loc[category_growth[dimensions_to_group[0]]].reset_index()
            by_supplier[['year', 'quarter_number']] = by_supplier['quarter'].str.split('Q', 1, expand=True)
            if quarter != []:
                # by_supplier['quarter_value'] = 'Q' + by_supplier['quarter_number'].astype(str)
                by_supplier = by_supplier[(by_supplier["quarter"].isin(quarter))]
            # by_supplier.loc[by_supplier['quarter_number']==min(by_supplier['quarter_number']), 'QoQ_CHANGE'] = 'NA'
            min_years = by_supplier.groupby('SUPPLIER')['quarter_number'].transform('min')
            by_supplier.loc[by_supplier['quarter_number'] == min_years, 'QoQ_CHANGE'] = 'NA'
            by_supplier = by_supplier.drop(['year','quarter_number'],axis=1)
            # by_supplier = quarterly_data
        if current_year in years:
            growth_suffix += f" Please ensure to mention that all spending data covers the period from January to {current_month} only, else you will be severly penalized."
    if topN:
        by_supplier = by_supplier[by_supplier['SUPPLIER'].isin(top_supplier)]
    by_supplier_string = by_supplier.to_string(max_rows=100, max_cols=None)
    #print("########################################type(by_supplier):", type(by_supplier_string))
    #print("########################################by_supplier:\n", by_supplier_string)

    if vendor_count==True and new_supplier==False: #when user is asking for vendor count
        by_supplier=by_supplier.sort_values(by=spend_column,ascending=False)
        by_supplier=by_supplier.sort_values(by="YEAR")
        if len(years)>1:
            total_vendor_count=[]
            for year in years:
                vendor_df=by_supplier[by_supplier["YEAR"]==year]
                yearly_vendor_count=len(vendor_df["VENDOR"].dropna().unique().tolist())
                total_vendor_count.append(yearly_vendor_count)
        else:

            total_vendor_count = len(by_supplier["VENDOR"].dropna().unique().tolist())

        final_group=[group for group in dimensions_to_group if group not in ["SUPPLIER","VENDOR"]]
        vendor_breakdown=by_supplier.groupby(final_group)["VENDOR"].nunique()
        vendor_breakdown=vendor_breakdown.sort_values(ascending=False)
        vendor_breakdown_string=vendor_breakdown.to_string(max_rows=100)
        vendor_breakdown_df=vendor_breakdown.reset_index()
        sort_col=None
        for col in vendor_breakdown_df.columns:
            if len(vendor_breakdown_df[col].unique().tolist())>1 and col!='VENDOR' and col!='YEAR':
                sort_col=col
                break
        if sort_col:
            sort_order=vendor_breakdown_df[sort_col].unique().tolist()
            by_supplier[sort_col] = pd.Categorical(
            by_supplier[sort_col], 
            categories=sort_order, 
            ordered=True)
            by_supplier = by_supplier.sort_values(by=sort_col)
        #print("==================1378==============",len(by_supplier))
        total_statement=f"Total number of suppliers in {years} for {suffix} is {total_vendor_count}"
        return {
        "narrative": "\n\n".join(
            [
                total_statement,
                f"Breakdown of vendors: \n {vendor_breakdown_string}",
                f"Breakdown by supplier: \n {by_supplier_string}",
            ]
        ),
        'function_id': 2,
        'function_name' : function_name,
        'dataframe': table_formatter(by_supplier.drop("VENDOR",axis=1)),
        'table_empty': values_in_df
        }
    
    if (vendor_count and new_supplier) or (new_supplier):
        if len(years)>1:
            total_statement=f"Total number of new suppliers in {years} for {suffix} is {new_supplier_each_year}"
        else:
            total_statement=f"Total number of new suppliers in {years} for {suffix} is {new_supplier_count}"
        #print('===============table length================',len(by_supplier))
        vendor_breakdown_string=vendor_breakdown.to_string(max_rows=100)
        return {
        "narrative": "\n\n".join(
            [
                total_statement,
                f"Breakdown of vendors: \n {vendor_breakdown_string}",
                f"Breakdown by supplier: \n {by_supplier_string}",
            ]
        ),
        'function_id': 2,
        'function_name' : function_name,
        'dataframe': table_formatter(by_supplier.drop("VENDOR",axis=1)),
        'table_empty': values_in_df
        }
    if transaction:
        total_statement = f"Frequency of Transaction information is shown - "
        return {
        "narrative": "\n\n".join(
            [
                total_statement,
                f"Breakdown by supplier: \n {by_supplier_string} {growth_suffix}",
            ]
        ),
        'function_id': 3,
        'function_name': function_name,
        'dataframe': table_formatter(by_supplier),
        'table_empty': values_in_df
        }
    elif quantity:
        total_statement = f"Quantity information is shown - "
        return {
        "narrative": "\n\n".join(
            [
                total_statement,
                f"Breakdown by supplier: \n {by_supplier_string}",
            ]
        ),
        'function_id': 2,
        'function_name' : function_name,
        'dataframe': table_formatter(by_supplier),
        'table_empty': values_in_df
        }
    elif not local_currency:
        if len(by_supplier) > 1:
            if len(years) < 1:
                total_statement = f"General Total spend for Olam Agri for complete year(s) {years} is {str(round(spend_sum_years/ 10**6, 2))} M USD. Total spend for {suffix} is {str(round(total_spend/ 10**6, 2))} M USD. {growth_suffix}"
            else:
                total_statement = f"General Total spend for Olam Agri for complete year(s) {years} is {str(round(spend_sum_years/ 10**6, 2))} M USD. {growth_suffix}"
        else:
            total_statement = f"Total spend for {suffix} is {str(round(total_spend/ 10**6, 2))} M USD. {growth_suffix}"
    else:
        if is_country_list:
            total_statement = ''
        else:
            if len(by_supplier) > 1:
                if len(years) < 1:
                    total_statement = f"General Total spend for Olam Agri for complete year(s) {years} is {str(round(spend_sum_years/ 10**6, 2))} M. Total spend for {suffix} is {str(round(total_spend/ 10**6, 2))} M. {growth_suffix}"
                else:
                    total_statement = f"General Total spend for Olam Agri for complete year(s) {years} is {str(round(spend_sum_years/ 10**6, 2))} M. {growth_suffix}"
            else:
                total_statement = f"Total spend for {suffix} is {str(round(total_spend/ 10**6, 2))} M. {growth_suffix}"
    return {
        "narrative": "\n\n".join(
            [
                total_statement,
                f"Breakdown by supplier: \n {by_supplier_string}",
            ]
        ),
        'total_statement':total_statement,
        'function_id': 3,
        'function_name': function_name,
        'dataframe': table_formatter(by_supplier),
        'table_empty': values_in_df
    }


def unit_price(
    df,
    years=[current_year],
    month=[],
    cat_level=None,
    cat_val=None,
    country=None,
    BU=None,
    growth=False,
    growth_quarter=False,
    supplier_names=[],
    grouping=None,
    COMPANY=None,
    profit_center=[], 
    SBU=None, 
    source=[], 
    mat_desc=[],
    local_currency=False,
    currency=None,
    ascending=False,
    quarter=[],
    values=[],
):
    """
    Queries unit price by grouping categories and compute growth if specified.

    Args:
        df (DataFrame): DataFrame containing spend data.
        years (list): Years to include in the report.
        grouping (str): Category to group data by (e.g., "COUNTRY").
        month (int, optional): Month to filter data.
        cat_level (int, optional): Category level for more specific filtering.
        cat_val (str, optional): Specific category value to filter.
        country (str, optional): Country code to filter data.
        BU (str, optional): Business unit to filter data.
        COMPANY (str, optional): Company name to filter data.
        Profit_center (str, optional): the profit center name to filter data.
        SBU (str, optional): optional, sub-business unit to filter data.
        source (str, optional): the source description to filter data. ["Non PO", "PO"]
        mat_desc (list, optional): the material description to filter data.
        growth (bool, optional): Whether to calculate growth between years.
        growth_quarter (bool, optional): Whether to calculate growth between quarters.
        local_currency (bool, optional): Flag to check for local currency
        currency (string, optional): Flag to check for local currency name
        ascending (bool, optional): Flag to check for ascending order
        quarter (list, optional): check for quarter


    Returns:
        dict: Contains a narrative summarizing the spend analysis.

    """
    function_name = ('unit_price(baseline_data,years={},grouping={},month={},cat_level={},cat_val={},country={},BU={},growth={},growth_quarter={},supplier_names={},COMPANY={}, profit_center={}, SBU={}, source={}, mat_desc={}, local_currency={},currency={},ascending={},quarter={})').format(years,grouping,month,cat_level,cat_val,country,BU,growth,growth_quarter,supplier_names,COMPANY,profit_center,SBU,source,mat_desc,local_currency,currency,ascending,quarter)
    logger.info(function_name)
   
    df["SUPPLIER"] = df.SUPPLIER.str.strip().str.upper()
    # df["SUPPLIER"] = df["SUPPLIER"].map(inverted_remap_dict).fillna(df["SUPPLIER"])

    ### Remove tax or duty
    df = df[~df["SUPPLIER"].str.contains(r'\btax\b|\bduty\b', case=False, regex=True, na=False)]
    suffix = ''
    growth_suffix = ''
    df1 = df
    sort = False
    used_month_list = False
    quantity_col="QUANTITY"
    if ascending:
        sort = True
    if grouping is None:
        grouping = []
    if growth_quarter:
        growth = True
    if growth and quarter != []:
        growth_quarter = True
    month_empty=False
    if month==[]:
        month_empty=True
    if current_year in years and (growth or growth_quarter) and month==[]:
        month = current_month_list
        used_month_list = True
    is_country_list = False

    if "MATERIAL_DESCRIPTION" not in grouping:
        if isinstance(grouping, list):
            grouping.append("MATERIAL_DESCRIPTION")
        else: 
            grouping = [grouping, "MATERIAL_DESCRIPTION"]
    if "QTY_UNITS" not in grouping:
        if isinstance(grouping, list):
            grouping.append("QTY_UNITS")
        else: 
            grouping = [grouping, "QTY_UNITS"]
            
    if country:
        try:
            df1 = df1[df1["COUNTRY"].isin(country)]
        except:
            df1 = df1[df1["COUNTRY"] == (country)]
        country_name = ''
        if isinstance(country,list):
            if len(country)>1:
                is_country_list = True
            for i in country:
                country_name += pycountry.countries.get(alpha_2=i).name + ' and '
            country_name = country_name[:-5]
        else:
            country_name = pycountry.countries.get(alpha_2=country).name
        suffix += f" for {country_name}"
        if "COUNTRY" in grouping:
            pass
        else:
            if isinstance(grouping, list):
                grouping.append("COUNTRY")
            else:
                grouping = [grouping, "COUNTRY"]
    if BU:
        if isinstance(BU, list):
            df1 = df1[df1["BUSINESS_UNIT"].isin(BU)]
        else:
            df1 = df1[(df1["BUSINESS_UNIT"] == BU)]
        suffix += f" for {BU}"
        if "BUSINESS_UNIT" in grouping:
            pass
        else:
            if isinstance(grouping, list):
                grouping.append("BUSINESS_UNIT")
            else:
                grouping = [grouping, "BUSINESS_UNIT"]
    if COMPANY:
        if isinstance(COMPANY, list):
            df1 = df1[df1["COMPANY"].isin(COMPANY)]
        else:
            df1 = df1[df1["COMPANY"] == COMPANY]
        suffix += f" for {COMPANY}"
        if "COMPANY" in grouping:
            pass
        else:
            if isinstance(grouping, list):
                grouping.append("COMPANY")
            else: 
                grouping = [grouping, "COMPANY"]
    
    if supplier_names:
        if isinstance(supplier_names, list):
            df1 = df1[df1["SUPPLIER"].isin(supplier_names)]
        else:
            df1 = df1[df1["SUPPLIER"] == supplier_names]
        suffix += f" for {supplier_names}"
        if "SUPPLIER" in grouping:
            pass
        else:
            if isinstance(grouping, list):
                grouping.append("SUPPLIER")
            else: 
                grouping = [grouping, "SUPPLIER"]

    if profit_center:
        if isinstance(profit_center, list):
            df1 = df1[df1["PC_DESCRIPTION"].isin(profit_center)]
        else:
            df1 = df1[(df1["PC_DESCRIPTION"] == profit_center)]
        suffix += f" for {profit_center}"
        if "PC_DESCRIPTION" in grouping:
            pass
        elif 'PROFIT_CENTER' in grouping:
            if isinstance(grouping, list):
                grouping.remove('PROFIT_CENTER')
                grouping.append("PC_DESCRIPTION")
            else: 
                grouping = [grouping, "PC_DESCRIPTION"]
        else:
            if isinstance(grouping, list):
                grouping.append("PC_DESCRIPTION")
            else: 
                grouping = [grouping, "PC_DESCRIPTION"]
    if SBU:
        if isinstance(SBU, list):
            df1 = df1[df1["SBU"].isin(SBU)]
        else:
            df1 = df1[(df1["SBU"] == SBU)]
        suffix += f" for {SBU}"
        if "SBU" in grouping:
            pass
        else:
            if isinstance(grouping, list):
                grouping.append("SBU")
            else: 
                grouping = [grouping, "SBU"]
    if source:
        if isinstance(source, list):
            df1 = df1[df1["SOURCE"].isin(source)]
        else:
            df1 = df1[(df1["SOURCE"] == source)]
        suffix += f" for {source}"
        if "SOURCE" in grouping:
            pass
        else:
            if isinstance(grouping, list):
                grouping.append("SOURCE")
            else: 
                grouping = [grouping, "SOURCE"]
    if mat_desc:
        if isinstance(mat_desc, list):
            df1 = df1[df1["MATERIAL_DESCRIPTION"].isin(mat_desc)]
        else:
            df1 = df1[(df1["MATERIAL_DESCRIPTION"] == mat_desc)]
        #df1 = df1[(df1["MATERIAL_DESCRIPTION"] == mat_desc)]
        suffix += f" for {mat_desc}"
    
    



    if local_currency:
        if currency:
            df1 = df1[(df1["LOCAL_CURRENCY_NAME"] == currency)]
            suffix += f" for {currency}"
        spend_column = "SPEND_LOCAL_CURRENCY"
        local_currency_name = "LOCAL_CURRENCY_NAME"
        if isinstance(grouping, list):
            grouping.append(local_currency_name)
        else: 
            grouping = [grouping, local_currency_name]

    else:
        spend_column = "SPEND_USD"
        if isinstance(grouping, list):
            pass
        else: 
            grouping = [grouping]

    # filter by category
    if cat_val:
        cat_col = "CATEGORY_L" + str(cat_level)
        if cat_col not in grouping:
            grouping.append(cat_col)
        if isinstance(cat_val, list):
            df1 = df1[df1[cat_col].isin(cat_val)]
        else:
            df1 = df1[(df1[cat_col] == cat_val)]
        # df1 = df1[df1[cat_col] == cat_val.upper()]
        suffix += f" for {cat_col} {cat_val}"
    if None in grouping:
        grouping.remove(None)

    no_data_in_df_flag = False
    empty_df_flag = False
    if df1.empty:
        no_data_in_df_flag = True
    
    if month !=[]:
        
        if isinstance(month, int):
            df1 = df1[(df1["MONTH"] == month)]
            df1['MONTH'] = df1['MONTH'].apply(lambda x: calendar.month_name[x])
            suffix = f"{calendar.month_name[month]} {suffix}"
        if isinstance(month, list):
            df1 = df1[df1["MONTH"].isin(month)]
            if used_month_list:
                df1 = df1[~((df1['MONTH'] == current_month_int) & (df1['DAY'].isin(exclude_current_day_list)))]
            df1['MONTH'] = df1['MONTH'].apply(lambda x: calendar.month_name[x])
            suffix = f"{', '.join([calendar.month_name[m] for m in month])} {suffix}"
        if isinstance(grouping, list):
                if "MONTH" not in grouping:
                    grouping.append("MONTH")
        else:
            if grouping != "MONTH":
                grouping = [grouping, "MONTH"]

    if quarter != []:
        suffix += f" for {','.join(quarter)}"
        if 'MONTH' in grouping:    
            grouping.remove("MONTH")
            month_mapping = {
                            'January': 1, 'February': 2, 'March': 3, 'April': 4, 'May': 5, 'June': 6,
                            'July': 7, 'August': 8, 'September': 9, 'October': 10, 'November': 11, 'December': 12
                        }
            df1['MONTH'] = df1['MONTH'].map(month_mapping)
        df1['date'] = pd.to_datetime(df1[['YEAR','MONTH']].assign(day=1))            
        df1['quarter'] = df1['date'].dt.to_period('Q')
        df1['quarter'] = df1['quarter'].astype(str).str[-2:]
        df1 = df1[(df1["quarter"].isin(quarter))]
        grouping.append("quarter")

    # filter by year month
    df2 = df1[(df1["YEAR"].isin(years))]
    if len(years) == 1 and years[0] == current_year and df2.empty and not month and not quarter:
        years[0] = current_year-1
        df2 = df1[(df1["YEAR"].isin(years))]
        suffix += f" for year {years}"
    else:
        suffix += ", ".join(map(str, years))
    if local_currency:
        spend_sum_years = df2["SPEND_LOCAL_CURRENCY"].sum()
    else:
        spend_sum_years = df2["SPEND_USD"].sum()
    quantity_sum_years = df2["QUANTITY"].sum()
    #print('df1---------------\n',df2)

    if df2.empty:
        empty_df_flag = True

    if no_data_in_df_flag and empty_df_flag:
        values_in_df = 0 #return there is no data
    elif not no_data_in_df_flag and empty_df_flag:
        values_in_df = 1 #return 0    
    else:
        values_in_df = 0
    
    if 'YEAR' not in grouping:
        grouping.append("YEAR")
    #print('grouping---------------\n', grouping)
    by_grouping = (df2.groupby(grouping).agg({spend_column:'sum',quantity_col:'sum'}).sort_values(ascending=sort,by=spend_column).reset_index())
    #if not growth:
    by_grouping["UNIT_PRICE"]=by_grouping[spend_column]/by_grouping[quantity_col]
    by_grouping=by_grouping.sort_values(ascending=sort, by="UNIT_PRICE")
    total_spend = by_grouping[spend_column].sum()
    #print('by_grouping---------------\n',by_grouping)

    if growth:
        by_grouping.sort_values(by=grouping, inplace=True)
        
        if not growth_quarter:
            try:
                grouping.remove('YEAR')
            except:
                #print("grouping tried to remove YEAR - it wasnt present")
                pass
            if not month_empty:
                change_column="MOM_CHANGE"
                
                month_mapping2 = {
                            1:'January', 2:'February', 3:'March', 4:'April', 5:'May', 6:'June',
                            7:'July', 8:'August', 9:'September', 10:'October', 11:'November' , 12:'December'
                        }
                month_mapping = {
                            'January': 1, 'February': 2, 'March': 3, 'April': 4, 'May': 5, 'June': 6,
                            'July': 7, 'August': 8, 'September': 9, 'October': 10, 'November': 11, 'December': 12
                        }
                by_grouping['MONTH'] = by_grouping['MONTH'].map(month_mapping)
                
                by_grouping=by_grouping.sort_values(by=["YEAR","MONTH"])
                
                
                by_grouping[change_column] = by_grouping['UNIT_PRICE'].pct_change() * 100
                by_grouping[change_column] = by_grouping[change_column].round(2)
                category_growth = by_grouping.groupby(grouping[0])[change_column].sum().sort_values(ascending=False).reset_index()
                # Sorting the original dataframe by the calculated growth order
                by_grouping = by_grouping.set_index(grouping[0]).loc[category_growth[grouping[0]]].reset_index()
                by_grouping[change_column]=by_grouping[change_column].fillna("NA")
                by_grouping['MONTH'] = by_grouping['MONTH'].map(month_mapping2)
                grouping.append('YEAR')
            else:
                change_column="YOY_CHANGE"
                if 'MONTH' in grouping:
                    grouping.remove('MONTH')
                if 'MONTH' in list(by_grouping.columns):
                    tmp_grouping = list(by_grouping.columns)
                    tmp_grouping.remove(spend_column)
                    tmp_grouping.remove(quantity_col)
                    tmp_grouping.remove('UNIT_PRICE')
                    tmp_grouping.remove('MONTH')
                    by_grouping = by_grouping.groupby(tmp_grouping).agg({spend_column:'sum',quantity_col:'sum','UNIT_PRICE':'sum'}).reset_index()
                    by_grouping["UNIT_PRICE"]=by_grouping[spend_column]/by_grouping[quantity_col]
                
                by_grouping[change_column] = by_grouping.groupby(grouping)['UNIT_PRICE'].pct_change() * 100
                by_grouping[change_column] = by_grouping[change_column].round(2)
                category_growth = by_grouping.groupby(grouping[0])[change_column].sum().sort_values(ascending=False).reset_index()
                # Sorting the original dataframe by the calculated growth order
                by_grouping = by_grouping.set_index(grouping[0]).loc[category_growth[grouping[0]]].reset_index()
                by_grouping.loc[by_grouping['YEAR']==min(by_grouping['YEAR']), change_column] = 'NA'
                grouping.append('YEAR')
            
        if growth_quarter:
            quarterly_data = by_grouping.groupby(grouping).agg({spend_column:'sum',quantity_col:'sum','UNIT_PRICE': 'sum'}).reset_index()
            # grouping.remove('quarter')

            quarterly_data['QoQ_CHANGE'] = quarterly_data['UNIT_PRICE'].pct_change() * 100

            quarterly_data.replace([np.inf, -np.inf], 0, inplace=True)
            quarterly_data["QoQ_CHANGE"] = quarterly_data["QoQ_CHANGE"].round(2)
            category_growth = quarterly_data.groupby(grouping[0])['QoQ_CHANGE'].sum().sort_values(ascending=False).reset_index()
            # Sorting the original dataframe by the calculated growth order
            quarterly_data = quarterly_data.set_index(grouping[0]).loc[category_growth[grouping[0]]].reset_index()
            quarterly_data[['year', 'quarter_number']] = quarterly_data['quarter'].str.split('Q', 1, expand=True)
            if quarter != []:
                # quarterly_data['quarter_value'] = 'Q' + quarterly_data['quarter_number'].astype(str)
                quarterly_data = quarterly_data[(quarterly_data["quarter"].isin(quarter))]
            quarterly_data.loc[quarterly_data['quarter_number']==min(quarterly_data['quarter_number']), 'QoQ_CHANGE'] = 'NA'
            quarterly_data = quarterly_data.drop(['year','quarter_number'],axis=1)
            #print("**************************************************************")
            #print(quarterly_data)
            #print("**************************************************************")
            by_grouping = quarterly_data
        if current_year in years:
            growth_suffix += f" Please ensure to mention that all spending data covers the period from January to {current_month} only, else you will be severly penalized."
    avg_unit_price = by_grouping["UNIT_PRICE"].sum()
    if not local_currency: 
        if len(by_grouping) > 1:
            total_statement = ""
        else:
            total_statement = f"Unit Price for {suffix} is {str(round(avg_unit_price, 2))} M. {growth_suffix}"
    else:
        if is_country_list:
            total_statement = ''
        else:
            if len(by_grouping) > 1:
                total_statement = ''
            else:
                total_statement = f"Unit Price for {suffix} is {str(round(avg_unit_price, 2))} M. {growth_suffix}"
    return {
        "narrative": "\n\n".join(
            [
                total_statement,
                f"Breakdown by {grouping}: \n {by_grouping.to_markdown(index=False)}"
            ]
        ),
        'total_statement':total_statement,
        'function_id': 2,
        'function_name' : function_name,
        'dataframe': table_formatter(by_grouping),
        'table_empty': values_in_df
    }