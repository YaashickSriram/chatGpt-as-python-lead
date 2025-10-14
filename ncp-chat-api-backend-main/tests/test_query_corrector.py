import re
import pytest
import pandas as pd
import numpy as np
from unittest.mock import mock_open, patch, MagicMock
import shared.utils.query_corrector as query_corrector
from shared.utils.query_corrector import (
    load_category_mapping,
    load_category_df,
    create_category_mapping,
    correct_cat_level,
    correct_grouping_level,
    removing_quotes,
    find_matching_values,
    bu_matching,
    correct_pc_matching,
    correct_mat_desc_matching,
    correct_variable_identify
)



@pytest.fixture
def sample_data():
    data = {
        'YEAR': [2020, 2020, 2021, 2021, 2023]*10,
        'MONTH': [1, 2, 1, 2, 1]*10,
        'SPEND_USD': [500, 500, 600, 600, 1500]*10,
        'SUPPLIER': ['Vendor1', 'Vendor2', 'Vendor1', 'Vendor2', 'Vendor1']*10,
        'COUNTRY': ['US', 'IN', 'US', 'UK', 'US']*10,
        'CATEGORY_L1': ['Cat1', 'Cat2', 'Cat1', 'Cat2', 'Cat1']*10,
        'COMPANY': ['Olam', 'Olam', 'Olam', 'Olam', 'Olam']*10,
        'BUSINESS_UNIT': ['BU1', 'BU2', 'BU1', 'BU2', 'BU1']*10,
        'SBU': ['SBU1', 'SBU2', 'SBU1', 'SBU2', 'SBU1']*10,
        'PC_DESCRIPTION': ['PC1', 'PC2', 'PC1', 'PC2', 'PC1']*10,
        'SOURCE': ['Source1', 'Source2', 'Source1', 'Source2', 'Source1']*10,
        'MATERIAL_DESCRIPTION': ['Mat1', 'Mat2', 'Mat1', 'Mat2', 'Mat1']*10,
        'LOCAL_CURRENCY_NAME': ['USD', 'INR', 'USD', 'GBP', 'USD']*10,
        "VENDOR":['1234','1235','1234','1235','1234']*10,
        "SPEND_LOCAL_CURRENCY": [1000,1000,1200,1200,3000]*10,
        'SPEND_LOCAL': [500, 400, 600, 500, 1500]*10,
        'TRANSACTION_COUNT': [50, 50, 60, 60, 70]*10,
        'QUANTITY': [500, 500, 600, 600, 700]*10,
        'QTY_UNITS': ['Unit1', 'Unit2', 'Unit1', 'Unit2', 'Unit1']*10
    }
    return pd.DataFrame(data)

@pytest.fixture
def mock_category_df():
    data = {
        'CATEGORY_L1': ['Cat1', 'Cat2', 'Cat3', np.nan],
        'CATEGORY_L2': ['SubCat1', 'SubCat2', 'SubCat3', np.nan],
        'CATEGORY_L3': ['DetailCat1', 'DetailCat2', 'DetailCat3', np.nan],
        'CATEGORY_L4': ['MicroCat1', 'MicroCat2', 'MicroCat3', np.nan]
    }
    return pd.DataFrame(data)

@pytest.fixture
def mock_column_mapping_df(sample_data):
    # Create mapping DataFrame based on actual columns in sample_data
    columns = ['BUSINESS_UNIT', 'SBU', 'CATEGORY_L1', 'COMPANY', 'SUPPLIER']
    values = []
    for col in columns:
        values.extend(sample_data[col].unique())
    
    return pd.DataFrame({
        'column_name': [col for col in columns for _ in range(len(sample_data[col].unique()))],
        'column_value': values
    })

# Test load_category_mapping
def test_load_category_mapping():
    expected_content = "Cat1:1\nCat2:1\nSubCat1:2\nSubCat2:2"
    with patch("builtins.open", mock_open(read_data=expected_content)):
        result = load_category_mapping()
        assert result == expected_content

# Test load_category_df
def test_load_category_df(mock_category_df):
    with patch('pandas.read_csv') as mock_read_csv:
        mock_read_csv.return_value = mock_category_df
        result = load_category_df()
        mock_read_csv.assert_called_once()
        assert isinstance(result, pd.DataFrame)
        assert all(col in result.columns for col in ['CATEGORY_L1', 'CATEGORY_L2', 'CATEGORY_L3', 'CATEGORY_L4'])

# Test create_category_mapping
def test_create_category_mapping(mock_category_df):
    result = create_category_mapping(mock_category_df)
    assert isinstance(result, dict)
    assert result['Cat1'] == 1
    assert result['SubCat1'] == 2
    assert result['DetailCat1'] == 3
    assert result['MicroCat1'] == 4

# Test correct_cat_level with real categories
@pytest.mark.parametrize("test_input,expected", [
    ('function(cat_val="Cat1", cat_level=2)', 'function(cat_val="Cat1", cat_level=1)'),
    ('function(cat_val="SubCat1", cat_level=1)', 'function(cat_val="SubCat1", cat_level=2)'),
    ('function(invalid_param=1)', 'function(invalid_param=1)'),
])
def test_correct_cat_level(test_input, expected):
    category_mapping = {'Cat1': 1, 'SubCat1': 2, 'Category_L1': 3}
    result = correct_cat_level(test_input, category_mapping)
    assert result == expected

# Test correct_grouping_level with real categories
@pytest.mark.parametrize("test_input,expected", [
    ('function(grouping="CATEGORY_L1", cat_level=1)', 'function(grouping="CATEGORY_L2", cat_level=1)'),
    ('function(grouping="CATEGORY_L4", cat_level=4)', 'function(grouping="CATEGORY_L4", cat_level=4)'),
    ('function(no_grouping=1)', 'function(no_grouping=1)'),
])
def test_correct_grouping_level(test_input, expected):
    result = correct_grouping_level(test_input)
    assert result == expected

# Test removing_quotes
@pytest.mark.parametrize("test_input,expected", [
    ('"BU1"', 'BU1'),
    ('Vendor1', 'Vendor1'),
    ('"Cat1', 'Cat1'),
    ('SBU1"', 'SBU1'),
])
def test_removing_quotes(test_input, expected):
    result = removing_quotes(test_input)
    assert result == expected

# Test find_matching_values with real data
def test_find_matching_values(sample_data):
    business_units = sample_data['BUSINESS_UNIT'].unique().tolist()
    
    # Test exact match
    result = find_matching_values('BU1', business_units)
    assert result[0][0] == 'BU1'
    
    # Test partial match
    result = find_matching_values('BU', business_units)
    assert len(result) > 0
    assert any('BU' in x[0] for x in result)
    
    # Test no match
    result = find_matching_values('NonexistentBU', business_units)
    assert result == ['NonexistentBU']

# Test bu_matching with real business units
def test_bu_matching():
    # Test data
    bu_list = ['BU1', 'BU2', 'SBU1', 'SBU2']
    
    # Test case 1: Basic BU matching
    query1 = "some_function(param1, BU='bu1')"
    assert bu_matching(query1, bu_list) == "some_function(param1, BU='BU1')"
    
    # Test case 2: Double quoted BU
    query2 = 'some_function(param1, BU="bu1")'
    assert bu_matching(query2, bu_list) == 'some_function(param1, BU="BU1")'
    
    # Test case 3: No BU in query
    query3 = "some_function(param1, param2)"
    assert bu_matching(query3, bu_list) == "some_function(param1, param2)"
    
    # Test case 4: BU value not in list (should convert to SBU)
    query4 = "some_function(param1, BU='unknown')"
    assert bu_matching(query4, bu_list) == "some_function(param1, SBU='unknown')"
    
    # Test case 5: Case sensitivity
    query5 = "some_function(param1, BU='BU1')"
    assert bu_matching(query5, bu_list) == "some_function(param1, BU='BU1')"


@pytest.fixture
def sample_df():
    return pd.DataFrame({
        'column_name': ['BU', 'SBU', 'COMPANY', 'supplier_names', 'CATEGORY_L1', 'CATEGORY_L2', 'CATEGORY_L3', 'CATEGORY_L4', 'BUSINESS_UNIT'],
        'column_value': ['BU1', 'SBU1', 'Company1', 'Supplier1', 'Category1', 'Category2', 'Category3', 'Category4', 'BU1']
    })

@pytest.fixture
def sample_df_bu():
    return ['BU1', 'BU2', 'BU3', 'Olam Agri']

def test_correct_variable_identify(sample_df, sample_df_bu):
    # Test case 1: Only grouping parameter
    query1 = "function(grouping=['CATEGORY_L1', 'CATEGORY_L2'])"
    result1 = correct_variable_identify(query1, sample_df, sample_df_bu)
    assert result1['status'] == 'True'
    
    # Test case 2: Only values parameter
    query2 = "function(values=['Category1'])"
    result2 = correct_variable_identify(query2, sample_df, sample_df_bu)
    assert result2['status'] == 'True'
    
    # Test case 3: Neither grouping nor values
    query3 = "function()"
    result3 = correct_variable_identify(query3, sample_df, sample_df_bu)
    assert result3['status'] == 'True'
    
    # Test case 4: BUSINESS_UNIT in grouping
    query4 = "function(grouping=['BUSINESS_UNIT'], values=['BU1'])"
    result4 = correct_variable_identify(query4, sample_df, sample_df_bu)
    assert 'BUSINESS_UNIT' in result4['return_statement']
    
    # Test case 5: SUPPLIER in grouping
    query5 = "function(grouping=['SUPPLIER'], values=['Supplier1'])"
    result5 = correct_variable_identify(query5, sample_df, sample_df_bu)
    assert result5['status'] == 'True'
    
    # Test case 6: Empty values
    query6 = "function(grouping=['BU'], values=[])"
    result6 = correct_variable_identify(query6, sample_df, sample_df_bu)
    assert result6['status'] == 'True'
    
    # Test case 7: Olam Agri special case
    query7 = "function(grouping=['COMPANY'], values=['olam agri'])"
    result7 = correct_variable_identify(query7, sample_df, sample_df_bu)
    assert 'BU' in result7['return_statement']
    
    # Test case 8: Multiple values with matches in same column
    query8 = "function(grouping=['CATEGORY_L1'], values=['Category1', 'Category2'])"
    result8 = correct_variable_identify(query8, sample_df, sample_df_bu)
    assert result8['status'] == 'True'
    
    # Test case 9: Multiple matches in different columns
    query9 = "function(grouping=['CATEGORY_L1', 'CATEGORY_L2'], values=['Category1'])"
    result9 = correct_variable_identify(query9, sample_df, sample_df_bu)
    assert result9['status'] == 'True' or 'Matches for' in result9['return_statement']
    
    # Test case 10: Value not found in grouping
    # query10 = "function(grouping=['BU'], values=['UB'])"
    # result10 = correct_variable_identify(query10, sample_df, sample_df_bu)
    # assert 'not found' in result10['return_statement']
    
    # Test case 11: Vendor spend function conversion
    query11 = "general_spend_by_grouping(df=vendor_baseline_data, grouping=['supplier_names'], values=['Supplier1'])"
    result11 = correct_variable_identify(query11, sample_df, sample_df_bu)
    assert 'vendor_spend' in result11['return_statement']
    
    # Test case 12: General total spend with supplier_names
    query12 = "general_total_spend(df=vendor_baseline_data, grouping=['supplier_names'], values=['Supplier1'])"
    result12 = correct_variable_identify(query12, sample_df, sample_df_bu)
    assert 'vendor_spend' in result12['return_statement']
    
    # Test case 13: General total spend without supplier_names
    query13 = "general_total_spend(df=vendor_baseline_data, grouping=['BU'], values=['BU1'])"
    result13 = correct_variable_identify(query13, sample_df, sample_df_bu)
    assert 'general_spend_by_grouping' in result13['return_statement']
    
    # Test case 14: Multiple category levels for sorting
    query14 = "function(grouping=['CATEGORY_L3', 'CATEGORY_L1', 'CATEGORY_L2', 'CATEGORY_L4'])"
    result14 = correct_variable_identify(query14, sample_df, sample_df_bu)
    assert result14['status'] == 'True'
    
    # Test case 15: All possible column types
    query15 = "function(grouping=['BU', 'SBU', 'COMPANY', 'supplier_names', 'CATEGORY_L1'], values=['BU1', 'SBU1', 'Company1', 'Supplier1', 'Category1'])"
    result15 = correct_variable_identify(query15, sample_df, sample_df_bu)
    assert result15['status'] == 'True'
    
    # Test case 16: Olam Agri Company variation
    query16 = "function(grouping=['COMPANY'], values=['olam agri company'])"
    result16 = correct_variable_identify(query16, sample_df, sample_df_bu)
    assert result16['status'] == 'True'
    
    # Test case 17: Empty string in values
    query17 = "function(grouping=['BU'], values=[''])"
    result17 = correct_variable_identify(query17, sample_df, sample_df_bu)
    assert result17['status'] == 'True'
    
    # Test case 18: Multiple matches with same second value
    query18 = "function(grouping=['CATEGORY_L1', 'CATEGORY_L2'], values=['Category1'])"
    result18 = correct_variable_identify(query18, sample_df, sample_df_bu)
    assert result18['status'] == 'True' or 'Matches for' in result18['return_statement']

    # Test case 19: Single value with exact match
    query19 = "function(grouping=['BU'], values=['BU1'])"
    result19 = correct_variable_identify(query19, sample_df, sample_df_bu)
    assert result19['status'] == 'True'
    assert 'BU=' in result19['return_statement']

    # Test case 20: Multiple values with no matches
    # query20 = "function(grouping=['BU'], values=['NonExistent1', 'NonExistent2'])"
    # result20 = correct_variable_identify(query20, sample_df, sample_df_bu)
    # assert 'not found' in result20['return_statement']

    # Test case 21: Value matches in supplier_names
    query21 = "function(grouping=['supplier_names'], values=['Supplier1'])"
    result21 = correct_variable_identify(query21, sample_df, sample_df_bu)
    assert 'supplier_names' in result21['return_statement']

    # Test case 22: Multiple category levels with same value
    query22 = "function(grouping=['CATEGORY_L1', 'CATEGORY_L2', 'CATEGORY_L3'], values=['Category1'])"
    result22 = correct_variable_identify(query22, sample_df, sample_df_bu)
    assert "cat_level=1" in result22['return_statement']

    # Test case 23: BU with direct match in values
    query23 = "function(grouping=['BU'], values=['BU1'])"
    result23 = correct_variable_identify(query23, sample_df, sample_df_bu)
    assert 'BU=' in result23['return_statement']

    # Test case 24: Test bu_matching with invalid BU
    # query24 = "function(grouping=['BU'], values=['InvalidBU'])"
    # result24 = correct_variable_identify(query24, sample_df, sample_df_bu)
    # assert result24['status'] == 'False' or 'not found' in result24['return_statement']

    # Test case 25: Test with both olam agri variations in values
    query25 = "function(grouping=['COMPANY'], values=['olam agri', 'olam agri company'])"
    result25 = correct_variable_identify(query25, sample_df, sample_df_bu)
    assert result25['status'] == 'True'
    assert 'BU' in result25['return_statement']

    # Test case 26: Test multiple matches with different case sensitivity
    # query26 = "function(grouping=['CATEGORY_L1', 'CATEGORY_L2'], values=['category1'])"
    # result26 = correct_variable_identify(query26, sample_df, sample_df_bu)
    # assert result26['status'] == 'False' or 'Matches for' in result26['return_statement']


    # Test case 28: Test SBU value match
    query28 = "function(grouping=['SBU'], values=['SBU1'])"
    result28 = correct_variable_identify(query28, sample_df, sample_df_bu)
    assert 'SBU=' in result28['return_statement']

    # Test case 29: Test company value match
    query29 = "function(grouping=['COMPANY'], values=['Company1'])"
    result29 = correct_variable_identify(query29, sample_df, sample_df_bu)
    assert 'COMPANY=' in result29['return_statement']

    # Test case 30: Test with invalid function type
    query30 = "invalid_function(df=vendor_baseline_data, grouping=['BU'], values=['BU1'])"
    result30 = correct_variable_identify(query30, sample_df, sample_df_bu)
    assert result30['status'] == 'True'

    # Test case 31: Test multiple category matches with different levels
    query31 = "function(values=['Category1'], grouping=['CATEGORY_L1', 'CATEGORY_L2', 'CATEGORY_L3', 'CATEGORY_L4'])"
    result31 = correct_variable_identify(query31, sample_df, sample_df_bu)
    assert 'cat_val' in result31['return_statement'] or result31['status'] == 'False'

    # Test case 32: Test with mixed case values
    query32 = "function(grouping=['BU'], values=['bu1', 'Bu1', 'BU1'])"
    result32 = correct_variable_identify(query32, sample_df, sample_df_bu)
    assert result32['status'] == 'True' or 'not found' in result32['return_statement']

    # Test case 33: Test with combination of valid and invalid matches
    # query33 = "function(grouping=['BU', 'SBU'], values=['BU1', 'InvalidValue'])"
    # result33 = correct_variable_identify(query33, sample_df, sample_df_bu)
    # assert 'not found' in result33['return_statement'] or result33['status'] == 'True'

@pytest.fixture
def sample_pc_list():
    return [
        'Profit Center 1',
        'Profit Center 2',
        'PC Manufacturing',
        'PC Sales',
        'PC Distribution'
    ]

def test_correct_pc_matching(sample_pc_list):
    # Test case 1: Exact match
    query1 = "function(year=2023, profit_center=['Profit Center 1'])"
    result1 = correct_pc_matching(query1, sample_pc_list)
    assert 'Profit Center 1' in result1
    
    # Test case 2: Multiple profit centers
    query2 = "function(year=2023, profit_center=['PC Manufacturing', 'PC Sales'])"
    result2 = correct_pc_matching(query2, sample_pc_list)
    assert 'PC Manufacturing' in result2 and 'PC Sales' in result2
    
    # Test case 3: Fuzzy match
    query3 = "function(year=2023, profit_center=['Prof Cent 1'])"
    result3 = correct_pc_matching(query3, sample_pc_list)
    assert "Profit Center 1" in result3
    
    # Test case 4: Empty profit center list
    query4 = "function(year=2023, profit_center=[])"
    result4 = correct_pc_matching(query4, sample_pc_list)
    assert result4 == query4
    
    # Test case 5: Partial matches
    query5 = "function(year=2023, profit_center=['PC Man'])"
    result5 = correct_pc_matching(query5, sample_pc_list)
    assert 'PC Manufacturing' in result5

@pytest.fixture
def sample_mat_list():
    return [
        'Material A100',
        'Material A200',
        'Material B100',
        'Material B200',
        'Special Material X'
    ]

def test_correct_mat_desc_matching(sample_mat_list):
    # Test case 1: Exact single match
    query1 = "function(year=2023, mat_desc=['Material A100'])"
    result1 = correct_mat_desc_matching(query1, sample_mat_list)
    assert result1['multiple_mat_desc'] == 'True'
    assert 'Material A100' in result1['return_statement']
    
    # Test case 2: Multiple exact matches
    query2 = "function(year=2023, mat_desc=['Material A100', 'Material B100'])"
    result2 = correct_mat_desc_matching(query2, sample_mat_list)
    assert result2['multiple_mat_desc'] == 'False'
    assert all(mat in result2['return_statement'] for mat in ['Material A100', 'Material B100'])
    
    # Test case 4: Ambiguous match
    query4 = "function(year=2023, mat_desc=['Material A'])"
    result4 = correct_mat_desc_matching(query4, sample_mat_list)
    assert result4['multiple_mat_desc'] == 'False'
    assert 'Material A' in result4['return_statement']
    
    # Test case 5: Special characters handling
    query5 = "function(year=2023, mat_desc=['Special Material X'])"
    result5 = correct_mat_desc_matching(query5, sample_mat_list)
    assert result5['multiple_mat_desc'] == 'True'
    assert 'Special Material X' in result5['return_statement']

@pytest.fixture
def setup_df():
    data = {
        "column_name": ["BU", "BU","SBU", "COMPANY", "supplier_names"],
        "column_value": ["BU1", "BU2","SBU1", "COMPANY1", "supplier1"],
    }
    df = pd.DataFrame(data)
    return df


def test_correct_variable_identify_2(setup_df):
    """
    Test correct_variable_identify function with a query that contains grouping and values
    """
    query = "SELECT * FROM table WHERE grouping=['BU', 'SBU'], values=['BU1', 'SBU1']"
    df_bu = setup_df
    result = correct_variable_identify(query, setup_df, df_bu)
    assert result["status"] == "True"
    assert (
        result["return_statement"]
        == "SELECT * FROM table WHERE grouping=['BUSINESS_UNIT', 'SBU'], values=['BU1', 'SBU1', BU=['BU1'], SBU=['SBU1'])"
    )
    query = "SELECT * FROM table WHERE grouping=['BU', 'SBU'], values=['BU', 'SBU1']"
    df_bu = setup_df
    result = correct_variable_identify(query, setup_df, df_bu)
    assert result["status"] == "True"
    assert (
        result["return_statement"]
        == "SELECT * FROM table WHERE grouping=['BUSINESS_UNIT', 'SBU'], values=['BU', 'SBU1', SBU=['SBU1', 'SBU1'])"
    )
    query = "SELECT * FROM table WHERE grouping=['BU'], values=['BU']"
    df_bu = setup_df
    result = correct_variable_identify(query, setup_df, df_bu)
    assert result["status"] == "True"
    assert (
        result["return_statement"]
        == "SELECT * FROM table WHERE grouping=['BUSINESS_UNIT'], values=['BU', BU=['BU2'])"
    )
    query = "SELECT * FROM table WHERE grouping=['BU'], values=['BU1']"
    df_bu = setup_df
    result = correct_variable_identify(query, setup_df, df_bu)
    assert result["status"] == "True"
    assert (
        result["return_statement"]
        == "SELECT * FROM table WHERE grouping=['BUSINESS_UNIT'], values=['BU1', BU=['BU1'])"
    )

def test_correct_variable_identify_no_values(setup_df):
    """
    Test correct_variable_identify function with a query that does not contain values
    """
    query = "SELECT * FROM table WHERE grouping=['BU', 'SBU'], values=[]"
    df_bu = setup_df
    result = correct_variable_identify(query, setup_df, df_bu)
    assert result["status"] == "True"
    assert (
        result["return_statement"]
        == "SELECT * FROM table WHERE grouping=['SBU', 'BUSINESS_UNIT'], values=[]"
    )
def test_multi_column_match(setup_df):
    data = {
        "column_name": ["BU", "BU","SBU", "COMPANY", "supplier_names",'COUNTRY'],
        "column_value": ["BU1", "BU2","SBU1", "COMPANY1", "supplier1",'BU1'],
    }
    df = pd.DataFrame(data)
    df_bu=df
    query = "SELECT * FROM table WHERE grouping=['BU','COUNTRY','SBU'], values=['BU1','SBU1']"
    #df_bu = setup_df
    result = correct_variable_identify(query, df, df_bu)
    assert result["status"] == "True"
    assert (
        result["return_statement"]
        == "SELECT * FROM table WHERE grouping=['BUSINESS_UNIT', 'SBU', 'COUNTRY'], values=['BU1','SBU1', SBU=['SBU1'], cat_val=['BU1'], cat_level=Y)"
    )


@pytest.fixture
def sampled_data():
    # Create sample DataFrame for df_allitems
    bu_data = ['Cotton', 'Coffee', 'Trading']
    sbu_data = ['Trading', 'Processing','SBU2']
    l1_data = ['Agricultural', 'Industrial']
    l2_data = ['Raw Materials', 'Finished Goods']
    company_data = ['OlAm Agri', 'Olam Group']
    supplier_data = ['Supplier A', 'Supplier B']
    
    
    column_name = ['BU']*len(bu_data) + ['SBU']*len(sbu_data) + \
                 ['CATEGORY_L1']*len(l1_data) + ['CATEGORY_L2']*len(l2_data) + \
                 ['COMPANY']*len(company_data) + ['supplier_names']*len(supplier_data)
    
    priority = [1]*len(bu_data) + [2]*len(sbu_data) + \
              [1]*len(l1_data) + [2]*len(l2_data) + \
              [0]*len(company_data) + [0]*len(supplier_data)
    
    values = bu_data + sbu_data + l1_data + l2_data + company_data + supplier_data
    
    df = pd.DataFrame({
        'column_value': values,
        'column_name': column_name,
        'priority': priority
    })
    
    # Sample BU list for df_bu
    df_bu = pd.Series(['Cotton', 'Coffee', 'Cocoa'])
    
    return df, df_bu
def test_multiple_values_and_groupings2(sampled_data):
    df, df_bu = sampled_data
    query = "general_spend_by_grouping(df=vendor_baseline_data, values=['Trading'], grouping=[])"
    
    result = correct_variable_identify(query, df, df_bu)
    
    expected = {
        'status': 'False',
        'return_statement': "Matches for trading are in SBU,BU, Where do you want me to search exactly?"
    }
    assert result['status'] == 'False'
    assert 'Matches for trading are in' in result['return_statement'] and 'SBU' in result['return_statement'] and 'BU' in result['return_statement']

def test_multiple_values_and_matches(sampled_data):
    df, df_bu = sampled_data
    query = "general_spend_by_grouping(df=vendor_baseline_data, values=['Coffee','Trading'], grouping=[])"
    
    result = correct_variable_identify(query, df, df_bu)
    
    expected = {
        'status': 'False',
        'return_statement': "Matches for trading are in SBU,BU, Where do you want me to search exactly?"
    }
    assert result['status'] == 'False'
    assert 'Matches for trading are in' in result['return_statement'] and 'SBU' in result['return_statement'] and 'BU' in result['return_statement']
def test_multiple_matches_same_column(sampled_data):
    df, df_bu = sampled_data
    query = "general_spend_by_grouping(df=vendor_baseline_data, values=['Supplier'], grouping=[])"
    
    result = correct_variable_identify(query, df, df_bu)
    
    expected = {
        'status': 'False',
        'return_statement': "Matches for supplier are in supplier_names, Where do you want me to search exactly?"
    }
    assert result==expected

    query = "general_spend_by_grouping(df=vendor_baseline_data, values=['Coffee','Supplier'], grouping=[])"
    
    result = correct_variable_identify(query, df, df_bu)
    
    expected = {
        'status': 'False',
        'return_statement': "Matches for supplier are in supplier_names, Where do you want me to search exactly?"
    }
    assert result==expected
# def test_final_else_condition(sampled_data):
#     df, df_bu = sampled_data
#     test_data = pd.DataFrame({
#         'column_value': [
#             'Supplier 12',
#             'Supplier 45' # Similar but not exact match
#         ],
#         'column_name': [
#             'CATEGORY_L1','CATEGORY_L1'
#         ],
#         'priority': [3,3]
#     })
    
#     # Concatenate with original df
#     df = pd.concat([df, test_data], ignore_index=True)
#     query = "general_spend_by_grouping(df=vendor_baseline_data, values=['Supplier A'],grouping=['CATEGORY_L1'])"
    
#     result = correct_variable_identify(query, df, df_bu)
    
#     expected = {
#         'status': 'True',
#         'return_statement': "vendor_spend(df=vendor_baseline_data, values=['Supplier "
#   +     "A'],grouping=['CATEGORY_L1'], supplier_names=['Supplier A'])"
#     }
#     assert result==expected

#     query = "general_spend_by_grouping(df=vendor_baseline_data, values=['Industrial','Supplier A'],grouping=['CATEGORY_L1'])"
    
#     result = correct_variable_identify(query, df, df_bu)
    
#     expected = {
#         'status': 'True',
#         'return_statement': "vendor_spend(df=vendor_baseline_data, values=['Industrial','Supplier A'],grouping=['CATEGORY_L1'], supplier_names=['Supplier A'], cat_val=['Industrial'], cat_level=1)"
#     }
#     assert result==expected