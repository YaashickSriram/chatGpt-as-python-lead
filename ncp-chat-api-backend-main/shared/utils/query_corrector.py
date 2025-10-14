import pandas as pd
import re
from fuzzywuzzy import process

def load_category_mapping():
    """
    Load category mapping from a text file.

    Reads a text file containing category mappings and returns the content as a string.

    Returns:
        str: Content of the category mapping file.
    """
    with open(f"./ncp_services/assets/mappings/category_mapping.txt", "r") as file:
        category_map = file.read()
    return category_map


def load_category_df(df):
    """
    Load category data from a CSV file.

    Reads a CSV file containing category data and returns it as a pandas DataFrame.

    Returns:
        DataFrame: Data loaded from the category CSV file.
    """
    cat_df=df[["CATEGORY_L1","CATEGORY_L2","CATEGORY_L3","CATEGORY_L4"]].copy()
    cat_df=cat_df.drop_duplicates()
    # return pd.read_csv("./ncp_services/assets/mappings/category_df.csv")
    return cat_df



def create_category_mapping(category_df):
    """
    Create a mapping of categories to their respective levels.

    Iterates through columns of a DataFrame to construct a mapping dictionary
    where keys are category values and values are category levels extracted from column names.

    Args:
        category_df (DataFrame): DataFrame containing category data.

    Returns:
        dict: Mapping of category values to category levels.
    """
    mapping = {}
    for col in category_df:
        cat_level = int(col[-1])  # Extract the level number from the column name
        for cat_val in category_df[col].dropna():
            mapping[cat_val] = cat_level
    return mapping


def correct_cat_level(function_call, category_mapping):
    """
    Correct the category level in a function call string based on a mapping.

    Searches for a category value in the function call, and if found, replaces the corresponding category level
    with the correct level from the mapping.

    Args:
        function_call (str): The string of the function call to be corrected.
        category_mapping (dict): Mapping of category values to their correct levels.

    Returns:
        str: The corrected function call.
    """
    cat_val_match = re.search(r'cat_val="([^"]+)"', function_call)
    if not cat_val_match:
        return function_call

    if 'CATEGORY_L' in cat_val_match.group(1):
        cat_val = cat_val_match.group(1)[-1]
    else:
        cat_val = cat_val_match.group(1)
    correct_cat_level = category_mapping.get(cat_val, None)

    if correct_cat_level is None:
        return function_call

    corrected_call = re.sub(
        r"cat_level=\d+", f"cat_level={correct_cat_level}", function_call
    )
    return corrected_call


def correct_grouping_level(function_call):
    """
    Correct the grouping level in a function call string.

    Searches for and adjusts the grouping level in the function call based on its category level.
    If the category level is found, the grouping level is incremented by 1.

    Args:
        function_call (str): The function call string to be corrected.

    Returns:
        str: The corrected function call.
    """
    grouping_match = re.search(r'grouping="CATEGORY_L[1-4]"', function_call)
    if not grouping_match:
        return function_call  # Return original if the specific grouping pattern is not found

    cat_level_match = re.search(r'cat_level="?(\d+)"?', function_call)
    if not cat_level_match:
        corrected_call = re.sub(
            r'grouping="CATEGORY_L\d+"',
            f'grouping="CATEGORY_L1"',
            function_call,
        )
        return corrected_call

    cat_level = cat_level_match.group(1)
    correct_level = int(cat_level) + 1
    if correct_level == 5:
        corrected_call = re.sub(
            r'grouping="CATEGORY_L\d+"',
            f'grouping="CATEGORY_L4"',
            function_call,
        )
    else:
        corrected_call = re.sub(
            r'grouping="CATEGORY_L\d+"',
            f'grouping="CATEGORY_L{correct_level}"',
            function_call,
        )
    return corrected_call

def removing_quotes(query):
    if query[0] == '"':
        query = query[1:]
    if query[-1] == '"':
        query = query[:-1]
    if query[0:3] == '```':
        query = query[3:]
    if query[-3:] == '```':
        query = query[:-3]
    return query

def find_matching_values(partial_name, list, threshold=85):
    # Use fuzzywuzzy's process.extract to find matches
    matches = process.extract(partial_name, list, limit=10)
    # Filter matches based on the threshold
    matching_values = [match for match in matches if match[1] >= threshold]
    print(matching_values)
    max_threshold = 0
    values = []
    for i in matching_values:
        if i[1] >= max_threshold:
            max_threshold = i[1]
            values.append(i)
    if matching_values == []:
        return  [(partial_name,100,0)]
    print("=========values_match",values)
    return values

def bu_matching(corrected_query,bu_list):
    match = re.search(r" BU=['\"]([^'\"]+)['\"]", corrected_query)
    if match:
        value = match.group(1)
        fuzzy_match = find_matching_values(value, bu_list)[0][0]
        if fuzzy_match not in bu_list:
            corrected_query = corrected_query.replace(' BU',' SBU')
        else:
            corrected_query = corrected_query.replace(value, fuzzy_match)
    return corrected_query

def correct_variable_identify(query,df,df_bu):
    # Find the part of the string that contains the values
    match1 = re.search(r"grouping=\[([^\]]*)\]", query)
    match2 = re.search(r"values=\[([^\]]*)\]", query)

    if match1 and match2:
        values_str = match1.group(1)
        grouping = [val.strip().strip("'").strip('"') for val in values_str.split(",")]
        values_str = match2.group(1)
        values = [val.strip().strip("'").strip('"') for val in values_str.split(",")]
        #print('grouping',grouping)
        #print('values',values)
    elif match1:
        values_str = match1.group(1)
        grouping = [val.strip().strip("'").strip('"') for val in values_str.split(",")]
        values = []
        #print('grouping1',grouping)
    elif match2:
        values_str = match2.group(1)
        values = [val.strip().strip("'").strip('"') for val in values_str.split(",")]
        grouping = []
        #print('values1',values)
    else:
        grouping = []
        values = []
        #print('no values found')

    if 'BUSINESS_UNIT' in grouping:#very few times this issue occurs
        grouping.remove('BUSINESS_UNIT')
        grouping.append('BU')

    if 'SUPPLIER' in grouping and query.startswith('unit_price'):
        pass
    else:
        if 'SUPPLIER' in grouping:
            grouping.remove('SUPPLIER')
    
    if grouping != []:
        df_filtered = df[df['column_name'].isin(grouping)]
    else:
        df_filtered = df
    # print('df_filtered-------------',df_filtered)
    BU, SBU, COMPANY, supplier_names, cat_val, cat_level = [], [], [], [], [], []
    values = [x.lower() for x in values]
    
    if ("olam agri" in values or "olam agri company" in values) and "COMPANY" in grouping :#exceptional case (when user asks for Olam Agri)
        if "olam agri" in values:
            values.remove("olam agri")
        if "olam agri company" in values:
            values.remove("olam agri company")
        if "BU" not in grouping:
            grouping.append("BU")
    if ("SUPPLIER" in values):
        values.remove("SUPPLIER")
    if "supplier" in values:
        values.remove("supplier")
    if values == [] or values == ['']:
        if grouping != [] and 'BU' in grouping:
                grouping.remove('BU')
                grouping.append('BUSINESS_UNIT')
                query = query.replace(match1.group(),'grouping='+str(grouping))
        if 'country' in query and 'supplier_names' not in query and query.startswith('general_total_spend(df=vendor_baseline_data'):
            query = query.replace('general_total_spend(df=vendor_baseline_data', 'general_spend_by_grouping(df=vendor_baseline_data')
        return {'status': 'True', 'return_statement': query}
    return_statement = ''
    returning_statement = False
    if len(values) > 1:
        
        for ind,i in enumerate(values):
            match = find_matching_values(i,df_filtered['column_value'])
            
            if len(match)>1:
                
                all_same = True  # Assume all are the same initially
                first_second_value = match[0][1]  # Store the first second value
                for k in match:
                    column = df['column_name'][k[2]]
                    if 'CATEGORY' in str(column) and k[1] != first_second_value:
                        all_same = False
                        break  # No need to check further if one is different
                if all_same:
                    # print('all are same-------------------------------')
                    match = [match[-1]]
            #print('match1------------------',match[0])
            
            if len(match) == 1 and match[0] == i:
                match = find_matching_values(i,df['column_value'])
            
            columns = []
            for j in match:
                
                columns.append(df['column_name'][j[2]])
            if len(match)>1 and len(set(columns))>1:
                return_statement += 'Matches for ' + str(i) +' are in '+ ",".join(set(columns)) + ', '
                returning_statement = True
            elif len(match)>1 and len(set(columns))==1:
                
                match = find_matching_values(i,df['column_value'])
                
                if len(match)>1:
                    return_statement = 'Matches for ' + str(i) +' are in '+ ",".join(set(columns)) + ', '
                    returning_statement = True
                else:
                    
                    filter_value = df['column_name'][match[0][2]]
                    if filter_value == 'supplier_names':
                        pass
                    elif filter_value not in grouping:
                        grouping.append(filter_value)
                    if filter_value == 'BU':
                        # query = query[:-1] + f", {filter_value}='{str(match[0][0])}')"
                        # query = bu_matching(query,df_bu)
                        BU.append(match[0][0])
                    elif filter_value == 'SBU':
                        SBU.append(match[0][0])
                    elif filter_value == 'COMPANY':
                        COMPANY.append(match[0][0])
                    elif filter_value == 'supplier_names':
                        supplier_names.append(match[0][0])
                    # elif 'CATEGORY' not in filter_value:
                    #     query = query[:-1] + f", {filter_value}='{str(match[0][0])}')"
                    else:
                        # query = query[:-1] + f", cat_val='{str(match[0][0])}', cat_level={filter_value[-1]})"
                        cat_val.append(match[0][0])
                        cat_level.append(filter_value[-1])
            else:
                try:
                    filter_value = df['column_name'][match[0][2]]
                    if filter_value == 'supplier_names':
                        pass
                    elif filter_value not in grouping:
                        grouping.append(filter_value)
                    if filter_value == 'BU':
                        # query = query[:-1] + f", {filter_value}='{str(match[0][0])}')"
                        # query = bu_matching(query,df_bu)
                        BU.append(match[0][0])
                    elif filter_value == 'SBU':
                        SBU.append(match[0][0])
                    elif filter_value == 'COMPANY':
                        COMPANY.append(match[0][0])
                    elif filter_value == 'supplier_names':
                        supplier_names.append(match[0][0])
                    # elif 'CATEGORY' not in filter_value:
                    #     query = query[:-1] + f", {filter_value}='{str(match[0][0])}')"
                    else:
                        # query = query[:-1] + f", cat_val='{str(match[0][0])}', cat_level={filter_value[-1]})"
                        cat_val.append(match[0][0])
                        cat_level.append(filter_value[-1])
                except:
                    if grouping[ind] == 'BU':
                        # grouping.remove('BU')
                        # grouping[ind] = 'BUSINESS_UNIT'
                        query = query[:-1] + f", BU='{str(i)}')"
                        query = bu_matching(query,df_bu)
                    else:
                        return_statement += str(match[0]) + f' is not found in {",".join(set(grouping))}. Please try again for it. '
                        returning_statement = True
    else:
        
        match = find_matching_values(values[0],df_filtered['column_value'])
        
        if len(match)>1:
            
            all_same = True  # Assume all are the same initially
            first_second_value = match[0][1]  # Store the first second value
            
            for k in match:
                
                column = df['column_name'][k[2]]
                
                if 'CATEGORY' in str(column) and k[1] != first_second_value:
                    #print('entered if-----------------')
                    all_same = False
                    break  # No need to check further if one is different
            if all_same:
                # print('all are same here-------------------------------')
                match = [match[-1]]

        
        if len(match) == 1 and match[0][0] == values[0]:
            match = find_matching_values(values[0],df['column_value'])
        
        columns = []
        for j in match:
            columns.append(df['column_name'][j[2]])
            
        if len(match)>1 and len(set(columns))>1:
            return_statement = 'Matches for ' + str(values[0]) +' are in '+ ",".join(set(columns)) + ', '
            returning_statement = True
        elif len(match)>1 and len(set(columns))==1:
            
            match = find_matching_values(values[0],df['column_value'])
            
            if len(match)>1:
                return_statement = 'Matches for ' + str(values[0]) +' are in '+ ",".join(set(columns)) + ', '
                returning_statement = True
            else:
                
                filter_value = df['column_name'][match[0][2]]
                if filter_value == 'supplier_names':
                    pass
                elif filter_value not in grouping:
                    grouping.append(filter_value)
                if filter_value == 'BU':
                    # query = query[:-1] + f", {filter_value}='{str(match[0][0])}')"
                    # query = bu_matching(query,df_bu)
                    BU.append(match[0][0])
                elif filter_value == 'SBU':
                    SBU.append(match[0][0])
                elif filter_value == 'COMPANY':
                    COMPANY.append(match[0][0])
                elif filter_value == 'supplier_names':
                    supplier_names.append(match[0][0])
                # elif 'CATEGORY' not in filter_value:
                #     query = query[:-1] + f", {filter_value}='{str(match[0][0])}')"
                else:
                    # query = query[:-1] + f", cat_val='{str(match[0][0])}', cat_level={filter_value[-1]})"
                    cat_val.append(match[0][0])
                    cat_level.append(filter_value[-1])
        else:
            
            try:
                # print('entered except-------------------')
                filter_value = df['column_name'][match[0][2]]
                if filter_value == 'supplier_names':
                    pass
                elif filter_value not in grouping:
                    grouping.append(filter_value)
                if filter_value == 'BU':
                    # query = query[:-1] + f", {filter_value}='{str(match[0][0])}')"
                    # query = bu_matching(query,df_bu)
                    BU.append(match[0][0])
                elif filter_value == 'SBU':
                    SBU.append(match[0][0])
                elif filter_value == 'COMPANY':
                    COMPANY.append(match[0][0])
                elif filter_value == 'supplier_names':
                    supplier_names.append(match[0][0])
                # elif 'CATEGORY' not in filter_value:
                #     query = query[:-1] + f", {filter_value}='{str(match[0][0])}')"
                else:
                    # query = query[:-1] + f", cat_val='{str(match[0][0])}', cat_level={filter_value[-1]})"
                    cat_val.append(match[0][0])
                    cat_level.append(filter_value[-1])
            except:
                if grouping[0] == 'BU':
                    # grouping.remove('BU')
                    # grouping[0] = 'BUSINESS_UNIT'
                    query = query[:-1] + f", BU='{str(match[0][0])}')"
                    query = bu_matching(query,df_bu)
                else:
                    return_statement += str(match[0]) + f' is not found in {",".join(set(grouping))}. Please try again for it. '
                    returning_statement = True
    if 'BU' in grouping:#this is the column name in the user data store file
        grouping.remove('BU')
        grouping.append('BUSINESS_UNIT')
    sort_order = ['BUSINESS_UNIT','SBU','CATEGORY_L1','CATEGORY_L2','CATEGORY_L3','CATEGORY_L4','COMPANY','supplier_names']
    sorted_grouping = []
    for i in sort_order:
        if i in grouping:
            grouping.remove(i)
            sorted_grouping.append(i)
    if match1:
        query = query.replace(match1.group(),'grouping='+str(sorted_grouping+grouping))
    if BU != []:
        query = query[:-1] + f", BU={BU})"
    # query = bu_matching(query,df_bu)
    if SBU != []:
        query = query[:-1] + f", SBU={SBU})"
    if COMPANY != []:
        query = query[:-1] + f", COMPANY={COMPANY})"
    if supplier_names != []:
        query = query[:-1] + f", supplier_names={supplier_names})"
    if cat_val != [] and cat_level != []:
        query = query[:-1] + f", cat_val={cat_val}, cat_level={max(cat_level)})"

    if 'supplier_names' in query and query.startswith('general_spend_by_grouping(df=vendor_baseline_data'):
        query = query.replace('general_spend_by_grouping(df=vendor_baseline_data', 'vendor_spend(df=vendor_baseline_data')
    if 'values' in query and 'supplier_names' in query and query.startswith('general_total_spend(df=vendor_baseline_data'):
        query = query.replace('general_total_spend(df=vendor_baseline_data', 'vendor_spend(df=vendor_baseline_data')
    if 'values' in query and 'supplier_names' not in query and query.startswith('general_total_spend(df=vendor_baseline_data'):
        query = query.replace('general_total_spend(df=vendor_baseline_data', 'general_spend_by_grouping(df=vendor_baseline_data')
    if 'country' in query and 'supplier_names' not in query and query.startswith('general_total_spend(df=vendor_baseline_data'):
        query = query.replace('general_total_spend(df=vendor_baseline_data', 'general_spend_by_grouping(df=vendor_baseline_data')
    #print('query----------------',query)
    if returning_statement:
        return_statement = return_statement + 'Where do you want me to search exactly?'
        return {'status': 'False', 'return_statement': return_statement}
    else:
        return {'status': 'True', 'return_statement': query}
    
def correct_pc_matching(query, pc_list):
    match = re.search(r" profit_center=\[(.*?)\]", query)
    # print('match',match)
    if match:
        if match.group(0) == ' profit_center=[]':
            return query
        else:
            pc = []
            values = match.group(1)
            values = [value.strip().strip("'\"") for value in values.split(',')]
            
            for i in values:
                fuzzy_match = find_matching_values(i, pc_list)[0][0]
                # print('fuzzy match',fuzzy_match)
                pc.append(fuzzy_match)
            query = query.replace(match.group(0), ' profit_center='+str(pc))
    return query


def correct_mat_desc_matching(query,md_list):
    
    match = re.search(r" mat_desc=\[(.*?)\]", query)
    #match_qty = re.search(r" quantity=(True|False)", query)
    #print('match',match)
    #print('match_qty',match_qty.group(0),match_qty.group(1))

    
    if match:
        #print("-----match.group-----",match.group(0),match.group(1))
        if match.group(0) == ' mat_desc=[]':
            pass
        else:
            md = []
            values = match.group(1)
            values = [value.strip().strip("'\"") for value in values.split("','")]
            
            for i in values:
                #print("================MATCHING VALUES=============",find_matching_values(i, md_list))
                
                fuzzy_match = find_matching_values(i, md_list)

                if len(fuzzy_match)>1:
                    for j in fuzzy_match:
                        md.append(j[0])
                    return {'multiple_mat_desc': 'False', 'return_statement': f"{i} matches with multiple materials like {md}. Please specify which material you are looking for"}
                # print('fuzzy match',fuzzy_match)
                else:
                    
                    md.append(fuzzy_match[0][0])
            query = query.replace(match.group(0), ' mat_desc='+str(md))
    return {'multiple_mat_desc': 'True', 'return_statement': query}