import pytest
import pandas as pd
from datetime import date,datetime
import shared.query_templates.queries as queries
from shared.query_templates.queries import (
    min_difference,
    country_code_to_name,
    table_formatter,
    general_total_spend,
    general_spend_by_grouping,
    custom_scorer,
    find_matching_vendors,
    fix_supplier_name,
    vendor_spend,
    unit_price
)
current_year = int(datetime.now().year)
current_month = datetime.now().strftime("%B")
current_month_int = int(datetime.now().month)
current_month_list = list(range(1,int(datetime.now().month+1)))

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

def test_min_difference():
    assert queries.min_difference([1, 5, 10, 15]) == 4
    assert queries.min_difference([10, 20, 30, 40]) == 10
    assert queries.min_difference([1, 2, 3, 4, 5]) == 1

def test_country_code_to_name():
    assert country_code_to_name("US") == "United States"
    assert country_code_to_name("DE") == "Germany"
    assert country_code_to_name("XXX") == "XXX"

def test_table_formatter(sample_data):
    formatted_table = table_formatter(sample_data)
    assert len(formatted_table) == 51  # 1 header row + 5 data rows
    assert formatted_table[0] == ['Country','Business Unit','Company','Profit Center','Source','Sub Business Unit','Material Description','Category L1','Vendor ID','Supplier','Year', 'Month', 'Spend in USD', 'Local Currency','Quantity','Quantity Units',"Spend in Local Currency", 'Transaction Count']

def test_general_total_spend(sample_data):
    sample_data['DAY'] = [1, 2, 3, 4, 5]*10
    result = general_total_spend(sample_data, years=[2023,2024],growth=True)
    assert "Total spend by year and growth %" in result["narrative"]
    assert result["dataframe"] == [['Year', 'Spend in USD', 'Year on Year Change%'], [2023, 15000, 'NA']]

    # Test total spend by year
    result = general_total_spend(sample_data, years=[2020, 2021])
    assert result["narrative"] == "Total spend by year: [['Year', 'Spend in USD'], [2020, 10000], [2021, 12000]]"
    assert result["dataframe"] == [['Year', 'Spend in USD'], [2020, 10000], [2021, 12000]]

    # Test total spend by year with growth
    result = general_total_spend(sample_data, years=[2020, 2021, 2022], growth=True)
    assert result["narrative"] == "Total spend by year and growth %: [['Year', 'Spend in USD', 'Year on Year Change%'], [2020, 10000, 'NA'], [2021, 12000, 19.999999999999996]]"
    assert result["dataframe"] == [['Year', 'Spend in USD', 'Year on Year Change%'], [2020, 10000, 'NA'], [2021, 12000, 19.999999999999996]]

    # Test total transaction count by year
    result = general_total_spend(sample_data, years=[2020, 2021], transaction=True)
    assert result["narrative"] == "Frequency of transaction by year:    YEAR  TRANSACTION_COUNT\n0  2020                  1\n1  2021                  1"
    assert result["dataframe"] == [['Year', 'Transaction Count'], [2020, 1], [2021, 1]]


    # Test with invalid month
    result = general_total_spend(sample_data, years=[2020, 2021], month=13)
    assert result["narrative"] == "Total spend :0. Total spend by year by month: Empty DataFrame\nColumns: [YEAR, MONTH, SPEND_USD]\nIndex: []"
    assert result["dataframe"] == [['Year', 'Month', 'Spend in USD']]

    # Test with local currency and currency
    result = general_total_spend(sample_data, years=[2020, 2021], local_currency=True, currency="USD")
    assert result["narrative"] == "Total spend by year: [['Year', 'Local Currency', 'Spend in Local Currency'], [2020, 'USD', 10000], [2021, 'USD', 12000]]"
    assert result["dataframe"] == [['Year', 'Local Currency', 'Spend in Local Currency'], [2020, 'USD', 10000], [2021, 'USD', 12000]]

    # Test with quarter and growth_quarter
    result = general_total_spend(sample_data, years=[2020, 2021, 2022], growth_quarter=True, quarter=['Q1', 'Q2'])
    assert result["narrative"] == "Total spend by year and growth %: [['Quarter', 'Spend in USD', 'Quarter on quarter Change%'], ['Q1', 22000, 'NA']]"
    assert result["dataframe"] == [['Quarter', 'Spend in USD', 'Quarter on quarter Change%'], ['Q1', 22000, 'NA']]

    # Test total transaction count by year
    result = general_total_spend(sample_data, years=[2020, 2021], transaction=True)
    assert result["narrative"] == "Frequency of transaction by year:    YEAR  TRANSACTION_COUNT\n0  2020                  1\n1  2021                  1"
    assert result["dataframe"] == [['Year', 'Transaction Count'], [2020, 1], [2021, 1]]

    # Test with current_month_list and current_month_int
    sample_data['DAY'] = [1, 2, 3, 4, 5]*10
    result = general_total_spend(sample_data, years=[2020, 2021, 2022], month=[1, 2])
    assert result["narrative"] == "Total spend :22000. Total spend by year by month:    YEAR  MONTH  SPEND_USD\n0  2020      1       5000\n1  2020      2       5000\n2  2021      1       6000\n3  2021      2       6000"
    assert result["dataframe"] == [['Year', 'Month', 'Spend in USD'], [2020, 'January', 5000], [2020, 'February', 5000], [2021, 'January', 6000], [2021, 'February', 6000]]

    # Test with exclude_current_day_list
    sample_data['DAY'] = [1, 2, 3, 4, 5]*10
    exclude_current_day_list = [5]
    result = general_total_spend(sample_data, years=[2020, 2021, 2022], month=[1, 2])
    assert result["narrative"] == "Total spend :22000. Total spend by year by month:    YEAR  MONTH  SPEND_USD\n0  2020      1       5000\n1  2020      2       5000\n2  2021      1       6000\n3  2021      2       6000"
    assert result["dataframe"] == [['Year', 'Month', 'Spend in USD'], [2020, 'January', 5000], [2020, 'February', 5000], [2021, 'January', 6000], [2021, 'February', 6000]]

    # Test with current_year in years
    
    result = general_total_spend(sample_data, years=[2020, 2021, 2022, 2024], growth=True)
    assert 'Dont forget to mention that all spends are from January to November' in result["narrative"]
    assert result["narrative"] == "Total spend by year and growth %: [['Year', 'Spend in USD', 'Year on Year Change%'], [2020, 10000, 'NA'], [2021, 12000, 19.999999999999996]]. Dont forget to mention that all spends are from January to November"
    assert result["dataframe"] == [['Year', 'Spend in USD', 'Year on Year Change%'], [2020, 10000, 'NA'], [2021, 12000, 19.999999999999996]]

    # Test with current_year not in years
    current_year = 2024
    result = general_total_spend(sample_data, years=[2020, 2021, 2022], growth=True)
    assert result["narrative"] == "Total spend by year and growth %: [['Year', 'Spend in USD', 'Year on Year Change%'], [2020, 10000, 'NA'], [2021, 12000, 19.999999999999996]]"
    assert result["dataframe"] == [['Year', 'Spend in USD', 'Year on Year Change%'], [2020, 10000, 'NA'], [2021, 12000, 19.999999999999996]]

    #Test for growth, transaction but not growth quarter
    result=general_total_spend(sample_data,years=[2021,2022],growth=True,transaction=True)
    assert result["narrative"]=="Total spend by year and growth %: [['Year', 'Transaction Count', 'Year on Year Change%'], [2021, 1, 'NA']]"
    assert result["dataframe"]==[['Year', 'Transaction Count', 'Year on Year Change%'], [2021, 1, 'NA']]
    #Test for growth, transaction and growth quarter
    result=general_total_spend(sample_data,years=[2021,2022],growth=True,transaction=True,growth_quarter=True,quarter=['Q1', 'Q2'])
    assert result["narrative"]=="Total spend by year and growth %: [['Quarter', 'Transaction Count', 'Quarter on quarter Change%'], ['Q1', 2, 'NA']]"
    assert result["dataframe"]==[['Quarter', 'Transaction Count', 'Quarter on quarter Change%'], ['Q1', 2, 'NA']]


def test_general_spend_by_grouping(sample_data):
    # Test case 1: Basic usage - grouping by year
    result = general_spend_by_grouping(sample_data, years=[2020, 2021], grouping="YEAR")
    expected_narrative = "General Total spend for Olam Agri for complete year(s) [2020, 2021] is 0.02 M USD. \n\nBreakdown by ['YEAR']: \n |   YEAR |   SPEND_USD |\n|-------:|------------:|\n|   2021 |       12000 |\n|   2020 |       10000 |"
    assert result["narrative"] == expected_narrative
    assert result["dataframe"] == [['Year', 'Spend in USD'], [2021, 12000], [2020, 10000]]

    # Test case 2: Filtering by country
    result = general_spend_by_grouping(sample_data, years=[2020, 2021], grouping="YEAR", country="US")
    
    assert "US" in result["narrative"] and "COUNTRY" in result["narrative"]
    assert result["dataframe"] == [['Country','Year', 'Spend in USD'], ['United States',2021, 6000], ['United States',2020, 5000]]


    # Test case 3: Filtering by month
    result = general_spend_by_grouping(sample_data, years=[2020, 2021], grouping="YEAR", month=[1, 2])
    expected_narrative = "General Total spend for Olam Agri for complete year(s) [2020, 2021] is 0.0 M USD. Total spend for January, February is 2.2 M USD."
    assert result["dataframe"] == [['Year', 'Month', 'Spend in USD'], 
                                [2021, 'February', 6000], [2021, 'January', 6000],
                                [2020, 'February', 5000], [2020, 'January', 5000]]


    # Test case 4: Filtering by category
    result = general_spend_by_grouping(sample_data, years=[2020, 2021], grouping="YEAR", cat_level=1, cat_val="Cat1")
    expected_narrative = "General Total spend for Olam Agri for complete year(s) [2020, 2021] is 0.0 M USD. Total spend for CATEGORY_L1 Cat1 is 1.1 M USD."
    assert result["dataframe"] == [['Category L1','Year', 'Spend in USD'], 
                                 ['Cat1', 2021, 6000], ['Cat1', 2020, 5000]]

    # Test case 5: Filtering by company
    result = general_spend_by_grouping(sample_data, years=[2020, 2021], grouping="YEAR", COMPANY="Olam")
    expected_narrative = "General Total spend for Olam Agri for complete year(s) [2020, 2021] is 0.0 M USD. Total spend for Olam is 2.2 M USD."
    assert result["dataframe"] == [['Company','Year', 'Spend in USD'], ['Olam',2021, 12000], ['Olam',2020, 10000]]

    # Test case 6: Filtering by business unit
    result = general_spend_by_grouping(sample_data, years=[2020, 2021], grouping="YEAR", BU="BU1")
    expected_narrative = "General Total spend for Olam Agri for complete year(s) [2020, 2021] is 0.0 M USD. Total spend for BU1 is 1.1 M USD."
    assert result["dataframe"] == [['Business Unit','Year', 'Spend in USD'], ['BU1',2021, 6000], ['BU1',2020, 5000]]

    # Test case 7: Transaction count
    result = general_spend_by_grouping(sample_data, years=[2020, 2021], grouping="YEAR", transaction=True)
    expected_narrative = "Frequency of Transaction information is shown - \nBreakdown by YEAR: \n |   YEAR |   TRANSACTION_COUNT |\n|-------:|-------------------:|\n|   2021 |                120 |\n|   2020 |                100 |"
    assert result["dataframe"] == [['Year', 'Transaction Count'], [2020, 1], [2021, 1]]

    # Test case 8: Filtering by profit center
    result = general_spend_by_grouping(sample_data, years=[2020, 2021], grouping=["YEAR",'PROFIT_CENTER'], profit_center="PC1")
    assert 'PC_DESCRIPTION' in result["narrative"] and "PC1" in result["narrative"]
    assert result["dataframe"] == [['Profit Center','Year', 'Spend in USD'], ['PC1',2021, 6000], ['PC1',2020, 5000]]

    # Test case 9: Filtering by sub-business unit  
    result = general_spend_by_grouping(sample_data, years=[2020, 2021], grouping="YEAR", SBU="SBU1")
    assert 'SBU' in result["narrative"] and "SBU1" in result["narrative"]
    assert result["dataframe"] == [['Sub Business Unit','Year', 'Spend in USD'], ['SBU1',2021, 6000], ['SBU1',2020, 5000]]

    # Test case 10: Filtering by source
    result = general_spend_by_grouping(sample_data, years=[2020, 2021], grouping="YEAR", source="Source1")
    expected_narrative = "General Total spend for Olam Agri for complete year(s) [2020, 2021] is 0.01 M USD. \n\nBreakdown by ['YEAR', 'SOURCE']: \n |   YEAR | SOURCE   |   SPEND_USD |\n|-------:|:---------|------------:|\n|   2021 | Source1  |        6000 |\n|   2020 | Source1  |        5000 |"
    assert result["narrative"] == expected_narrative
    assert result["dataframe"] == [['Source','Year', 'Spend in USD'], ['Source1',2021, 6000], ['Source1',2020, 5000]]

    # Test case 11: Filtering by material description
    result = general_spend_by_grouping(sample_data, years=[2020, 2021], grouping="YEAR", mat_desc="Mat1")
    expected_narrative = "General Total spend for Olam Agri for complete year(s) [2020, 2021] is 0.01 M USD. \n\nBreakdown by ['YEAR', 'MATERIAL_DESCRIPTION']: \n |   YEAR | MATERIAL_DESCRIPTION   |   SPEND_USD |\n|-------:|:-----------------------|------------:|\n|   2021 | Mat1                   |        6000 |\n|   2020 | Mat1                   |        5000 |"
    assert result["narrative"] == expected_narrative
    assert result["dataframe"] == [['Material Description','Year', 'Spend in USD'], ['Mat1',2021, 6000], ['Mat1',2020, 5000]]

    # Test case 12: Filtering by local currency
    result = general_spend_by_grouping(sample_data, years=[2020, 2021], grouping="YEAR", local_currency=True, currency="USD")
    
    assert result["narrative"] == "General Total spend for Olam Agri for complete year(s) [2020, 2021] is 0.02 M. \n\nBreakdown by ['YEAR', 'LOCAL_CURRENCY_NAME']: \n |   YEAR | LOCAL_CURRENCY_NAME   |   SPEND_LOCAL_CURRENCY |\n|-------:|:----------------------|-----------------------:|\n|   2021 | USD                   |                  12000 |\n|   2020 | USD                   |                  10000 |"
    assert result["dataframe"] == [['Year', 'Local Currency', 'Spend in Local Currency'], [2021, 'USD', 12000], [2020, 'USD', 10000]]

    # Test case 13: Filtering by quantity
    result = general_spend_by_grouping(sample_data, years=[2020, 2021], grouping="YEAR", quantity=True)
    expected_narrative = "Quantity information is shown - \nBreakdown by YEAR: \n |   YEAR |   QUANTITY |\n|-------:|-----------:|\n|   2021 |        120 |\n|   2020 |        100 |"
    assert result["dataframe"] == [['Material Description','Year', 'Quantity', 'Quantity Units'], ['Mat1', 2021, 6000 ,'Unit1'], ['Mat2',2021, 6000, 'Unit2'],['Mat1', 2020, 5000 ,'Unit1'], ['Mat2',2020, 5000, 'Unit2']]

    # Test case 15: Growth with country filter
    result = general_spend_by_grouping(sample_data, years=[2020, 2021, 2022], grouping=["YEAR", "COUNTRY"], country="US", growth=True)
    expected_narrative = "General Total spend for Olam Agri for complete year(s) [2020, 2021, 2022] is 0.01 M USD. \n\nBreakdown by ['COUNTRY', 'YEAR']: \n | COUNTRY   |   YEAR |   SPEND_USD | YOY_CHANGE   |\n|:----------|-------:|------------:|:-------------|\n| US        |   2020 |        5000 | NA           |\n| US        |   2021 |        6000 | 20.0         |"
    assert result["narrative"] == expected_narrative
    assert result["dataframe"] == [['Country','Year', 'Spend in USD', 'Year on Year Change%'], 
                                 ['United States',2020, 5000, 'NA'],
                                 ['United States',2021, 6000, 20.0]]

    # Test case 16: Growth with category filter
    result = general_spend_by_grouping(sample_data, years=[2020, 2021, 2022], grouping=["YEAR", "CATEGORY_L1"], cat_level=1, cat_val="Cat1", growth=True)
    expected_narrative = "General Total spend for Olam Agri for complete year(s) [2020, 2021, 2022] is 0.01 M USD. \n\nBreakdown by ['CATEGORY_L1', 'YEAR']: \n | CATEGORY_L1   |   YEAR |   SPEND_USD | YOY_CHANGE   |\n|:--------------|-------:|------------:|:-------------|\n| Cat1          |   2020 |        5000 | NA           |\n| Cat1          |   2021 |        6000 | 20.0         |"
    assert result["narrative"] == expected_narrative
    assert result["dataframe"] == [['Category L1','Year', 'Spend in USD', 'Year on Year Change%'], 
                                 ['Cat1',2020,  5000, 'NA'],
                                 ['Cat1',2021,  6000, 20.0]]
    #test for quarter
    result = general_spend_by_grouping(sample_data, years=[2020, 2021, 2022],month=[1,2], grouping=["YEAR","MONTH"],quarter=['Q1'])
    assert result["narrative"]=="General Total spend for Olam Agri for complete year(s) [2020, 2021, 2022] is 0.02 M USD. \n\nBreakdown by ['YEAR', 'quarter']: \n |   YEAR | quarter   |   SPEND_USD |\n|-------:|:----------|------------:|\n|   2021 | Q1        |       12000 |\n|   2020 | Q1        |       10000 |"
    assert result["dataframe"]==[['Year', 'Quarter', 'Spend in USD'], [2021, 'Q1', 12000], [2020, 'Q1', 10000]]

    #test for growth is true but growth_quarter is false
    result = general_spend_by_grouping(sample_data, month=[1,2], grouping=["MONTH"],growth=True)
    assert result["narrative"]=="Total spend for January, February 2024 is 0.0 M USD.  Please ensure to mention that all spending data covers the period from January to November only, else you will be severly penalized.\n\nBreakdown by ['MONTH', 'YEAR']: \n | MONTH   | YEAR   | SPEND_USD   | MOM_CHANGE   |\n|---------|--------|-------------|--------------|"
    assert result["dataframe"]==[['Year','Month', 'Spend in USD', 'Month on Month Change%']]

    #test for growth and growth_quarter is true
    result = general_spend_by_grouping(sample_data, month=[1,2],years=[2021, 2022], grouping=["YEAR","MONTH"],quarter=['Q1'], growth=True, growth_quarter=True)
    assert "QoQ_CHANGE" in result["narrative"] and "quarter" in result["narrative"]
    assert result["dataframe"]==[['Year','Quarter', 'Spend in USD', 'Quarter on quarter Change%'],[2021,'Q1',12000,'NA']]

    #test for growth is true but growth_quarter is false and month=[]
    result = general_spend_by_grouping(sample_data, years=[2021,2022],country="US", grouping=["YEAR","MONTH"],growth=True)
    assert result["narrative"]=="Total spend for  for United States2021, 2022 is 0.01 M USD. \n\nBreakdown by ['COUNTRY', 'YEAR']: \n | COUNTRY   |   YEAR |   SPEND_USD | YOY_CHANGE   |\n|:----------|-------:|------------:|:-------------|\n| US        |   2021 |        6000 | NA           |"
    assert result["dataframe"]==[['Country','Year', 'Spend in USD', 'Year on Year Change%'],['United States',2021,6000,"NA"]]

    #test for multi country
    result = general_spend_by_grouping(sample_data, years=[2020], grouping=["YEAR","COUNTRY"],country=["US","IN"])
    assert "IN" in result["narrative"] and "US" in result["narrative"]
    assert result["dataframe"]==[['Country','Year', 'Spend in USD'], ['India',2020, 5000], ['United States',2020, 5000]]

    #test for month!=[]
    result = general_spend_by_grouping(sample_data, month=1, grouping=["MONTH","BUSINESS_UNIT"],BU=["BU1","BU2"])
    assert result["narrative"]=="Total spend for January  for ['BU1', 'BU2']2024 is 0.0 M USD. \n\nBreakdown by ['MONTH', 'BUSINESS_UNIT', 'YEAR']: \n | MONTH   | BUSINESS_UNIT   | YEAR   | SPEND_USD   |\n|---------|-----------------|--------|-------------|"
    assert result["dataframe"]==[['Business Unit','Year','Month',  'Spend in USD']]

    #test for multi company,sbu,pc
    result = general_spend_by_grouping(sample_data, years=[2020,2021], grouping=["YEAR", "COMPANY", "SBU", "PC_DESCRIPTION"], COMPANY=["Olam Agri", "Olam Agri2"], SBU=["SBU1","SBU2"], profit_center=["PC1","PC2"],ascending=True)
    assert result["narrative"]=="Total spend for  for ['Olam Agri', 'Olam Agri2'] for ['PC1', 'PC2'] for ['SBU1', 'SBU2']2020, 2021 is 0.0 M USD. \n\nBreakdown by ['YEAR', 'COMPANY', 'SBU', 'PC_DESCRIPTION']: \n | YEAR   | COMPANY   | SBU   | PC_DESCRIPTION   | SPEND_USD   |\n|--------|-----------|-------|------------------|-------------|"
    assert result["dataframe"]==[['Company','Profit Center','Sub Business Unit','Year','Spend in USD']]

    #test for if len(years) == 1 and years[0] == current_year and df2.empty and not month and not quarter
    result = general_spend_by_grouping(sample_data, years=[2024], grouping=["YEAR"], ascending=True)
    assert result["narrative"]=="Total spend for  for year [2023] is 0.02 M USD. \n\nBreakdown by ['YEAR']: \n |   YEAR |   SPEND_USD |\n|-------:|------------:|\n|   2023 |       15000 |"
    assert result["dataframe"]==[['Year','Spend in USD'],[2023,15000]]

    sample_data['DAY'] = [1, 2, 3, 4, 5]*10
    result=general_spend_by_grouping(sample_data, years=[2021, 2022,2024], grouping=[], BU=['BU1'],profit_center=['PC1'],COMPANY=['Olam'],growth=True)
    assert 'BU' in result['narrative'] and 'PC' in result['narrative'] and 'COMPANY' in result['narrative']

    sample_data['DAY'] = [1, 2, 3, 4, 5]*10
    result=general_spend_by_grouping(sample_data, years=[2021, 2022,2024], BU=['BU1'],profit_center=['PC1'],COMPANY=['Olam'],growth=True)
    assert 'BU' in result['narrative'] and 'PC' in result['narrative'] and 'COMPANY' in result['narrative']

def test_custom_scorer():
    # Test case 1: Exact match
    
    # Test case 2: Case insensitive match
    assert custom_scorer("Apple", "apple") == 100
    
    # Test case 3: Close match with minor differences
    assert custom_scorer("apple in", "apple inc") > 80
    
    # Test case 4: Completely different strings
    assert custom_scorer("apple", "microsoft") < 50
    
    # Test case 5: Special characters
    assert custom_scorer("apple & co", "apple and co") > 80
    
    # Test case 6: Numbers
    assert custom_scorer("apple 123", "apple 1234") > 90

def test_find_matching_vendors():
    # Test case 1: Exact match
    vendor_list = ["Apple Inc", "Microsoft", "Google"]
    df1={'VENDOR_NAME':["Apple Inc", "Microsoft", "Google"],
         'COUNTRY':['US','UK','US']}
    df1=pd.DataFrame(df1)
    assert find_matching_vendors("Apple Inc", df1) == [("Apple Inc",100.0)]
    
    # Test case 2: Close matches
    matches = find_matching_vendors("apple", df1)
    assert len(matches) == 1
    
    
    # Test case 3: No matches
    vendor_list = ["Apple Inc", "Microsoft", "Google"]
    assert find_matching_vendors("Amazon", df1) == [("Amazon",0.0)]
    
    # Test case 4: Case insensitive matching
    df1 = pd.DataFrame({'VENDOR_NAME':["APPLE INC", "apple inc", "Apple Inc"]})
    matches = find_matching_vendors("apple", df1)
    assert len(matches) == 3
    #assert all(vendor in vendor_list for vendor in matches)

def test_fix_supplier_name():
    # Test case 1: Exact match in mapping
    df1=pd.DataFrame({'SUPPLIER':["Apple Inc", "Microsoft", "Google"],
         'COUNTRY':['US','UK','US']})
    assert fix_supplier_name("apple inc", df1) == ["Apple Inc"]
    
    # Test case 2: No match in mapping
    df1=pd.DataFrame({'SUPPLIER':["Apple Inc", "Microsoft Corporation"],
         'COUNTRY':['US','UK']})
    assert fix_supplier_name("google", df1) == ["google"]
    
    # Test case 3: Case insensitive match
    df1=pd.DataFrame({'SUPPLIER':["Apple Inc.", "Microsoft Corporation"],
         'COUNTRY':['US','UK']})
    assert fix_supplier_name("APPLE INC", df1) == ["Apple Inc."]
    
    # Test case 4: Special characters
    df1=pd.DataFrame({'SUPPLIER':["Apple and Company", "Microsoft Corporation"],
         'COUNTRY':['US','UK']})
    assert fix_supplier_name("pear", df1) == ["pear"]
    assert fix_supplier_name("microsoft-corp", df1) == ["Microsoft Corporation"]



def test_vendor_spend(sample_data):
    # Test case 1: Basic usage - vendor spend by year
    result = vendor_spend(sample_data, supplier_names=["Vendor1"], years=[2020, 2021])
    expected_narrative = "General Total spend for Olam Agri for complete year(s) [2020, 2021] is 0.01 M USD. \n\nBreakdown by supplier: \n   SUPPLIER  YEAR  SPEND_USD\n0  VENDOR1  2021       6000\n1  VENDOR1  2020       5000"
    assert result["narrative"] == expected_narrative
    assert result["dataframe"] == [['Supplier','Year', 'Spend in USD'], ['VENDOR1',2021, 6000], ['VENDOR1',2020, 5000]]

    # Test case 2: Vendor spend with country filter
    result = vendor_spend(sample_data, supplier_names=["Vendor1"], years=[2020, 2021], country="US")
    assert result["dataframe"] == [['Country','Supplier','Year', 'Spend in USD'], 
                                    ['United States','VENDOR1',2021, 6000], 
                                    ['United States','VENDOR1',2020, 5000]]


    # Test case 3: Vendor spend with month filter
    result = vendor_spend(sample_data, supplier_names=["Vendor1"], years=[2020, 2021], month=[1])
    assert result["dataframe"] == [['Supplier','Year', 'Month', 'Spend in USD'], 
                                 ['VENDOR1',2021, 'January', 6000],
                                 ['VENDOR1',2020, 'January', 5000]]

    # Test case 4: Vendor spend with category filter
    result = vendor_spend(sample_data, supplier_names=["Vendor1"], years=[2020, 2021], cat_level=1, cat_val="Cat1")
    assert result["dataframe"] == [['Category L1','Supplier','Year', 'Spend in USD'], 
                                 ['Cat1','VENDOR1',2021, 6000],
                                 ['Cat1','VENDOR1',2020, 5000]]

    # Test case 5: Vendor spend with business unit filter
    result = vendor_spend(sample_data, supplier_names=["Vendor1"], years=[2020, 2021], BU="BU1")
    assert result["dataframe"] == [['Business Unit','Supplier','Year', 'Spend in USD'], 
                                 ['BU1','VENDOR1',2021, 6000],
                                 ['BU1','VENDOR1',2020, 5000]]

    # Test case 6: Vendor spend with growth calculation
    result = vendor_spend(sample_data, supplier_names=["Vendor1"], years=[2020, 2021, 2022], growth=True)
    assert "YOY_CHANGE" in result["narrative"]
    assert result["dataframe"] == [['Supplier','Year', 'Spend in USD', 'Year on Year Change%'], 
                                 ['VENDOR1',2020, 5000, 'NA'],
                                 ['VENDOR1',2021, 6000, 20.0]]

    # Test case 7: Vendor spend with local currency
    result = vendor_spend(sample_data, supplier_names=["Vendor1"], years=[2020, 2021], local_currency=True,country='US')
    assert 'LOCAL_CURRENCY_NAME' in result["narrative"]
    assert result["dataframe"] == [['Country','Supplier','Year', 'Local Currency', 'Spend in Local Currency'], 
                                 ['United States','VENDOR1',2021, 'USD', 12000],
                                 ['United States','VENDOR1',2020, 'USD', 10000]]

    # Test case 8: Vendor spend with quantity
    result = vendor_spend(sample_data, supplier_names=["Vendor1"], years=[2020, 2021], quantity=True)
    assert "MATERIAL_DESCRIPTION" in result["narrative"]
    assert result["dataframe"] == [['Material Description','Supplier','Year',  'Quantity', 'Quantity Units'], 
                                 ['Mat1','VENDOR1',2021, 6000, 'Unit1'],
                                 ['Mat1','VENDOR1',2020, 5000, 'Unit1']]
    # Test case 9: Empty dataset
    empty_df = pd.DataFrame(columns=sample_data.columns)
    result = vendor_spend(empty_df, years=[2020])
    assert result["table_empty"] == 0

    # Test case 10: Multiple countries list
    result = vendor_spend(sample_data, years=[2020, 2021], country=["US", "IN"])
    assert "US" in result["narrative"] and "IN" in result["narrative"]

    # Test case 11: Test quarter functionality
    result = vendor_spend(sample_data, month=[1,2],years=[2020, 2021], quarter=["Q1"],grouping=["YEAR","MONTH"])
    assert "Q1" in result["narrative"]

    # Test case 12: Test transaction count
    result = vendor_spend(sample_data, years=[2020, 2021], transaction=True)
    assert "Frequency of Transaction information is shown" in result["narrative"]

    # Test case 13: Test vendor count
    result = vendor_spend(sample_data, years=[2020, 2021], vendor_count=True)
    assert "Total number of suppliers" in result["narrative"]

    # Test case 14: Test new supplier flag
    result = vendor_spend(sample_data, years=[2020, 2021], new_supplier=True)
    assert "Total number of new suppliers" in result["narrative"]

    # Test case 15: Test both vendor_count and new_supplier flags
    result = vendor_spend(sample_data, years=[2020, 2021], vendor_count=False, new_supplier=True)
    assert "Total number of new suppliers" in result["narrative"]

    # Test case 16: Test profit center functionality
    result = vendor_spend(sample_data, years=[2020, 2021], profit_center="PC1")
    assert "PC1" in result["narrative"]

    # Test case 17: Test SBU functionality
    result = vendor_spend(sample_data, years=[2020, 2021], SBU="SBU1")
    assert "SBU1" in result["narrative"]

    # Test case 18: Test source functionality
    result = vendor_spend(sample_data, years=[2020, 2021], source="Source1")
    assert "Source1" in result["narrative"]

    # Test case 19: Test material description functionality
    result = vendor_spend(sample_data, years=[2020, 2021], mat_desc="Mat1")
    assert "Mat1" in result["narrative"]

    # Test case 20: Test local currency with specific currency
    result = vendor_spend(sample_data, years=[2020, 2021], local_currency=True,country="IN" ,currency="INR")
    assert "INR" in str(result["dataframe"])

    # Test case 21: Test growth with current year
    current_year = 2023
    result = vendor_spend(sample_data, years=[current_year], growth=True)
    assert "YOY_CHANGE" in result["narrative"]

    # Test case 22: Test growth with months
    result = vendor_spend(sample_data, years=[2020, 2021], growth=True, month=[1, 2])
    assert "Month on Month Change%" in str(result["dataframe"])

    # Test case 23: Test growth with quarters
    result = vendor_spend(sample_data, years=[2020, 2021], growth=True, quarter=["Q1"])
    assert "Quarter on quarter Change%" in str(result["dataframe"])

    # Test case 24: Test ascending sort
    result = vendor_spend(sample_data, years=[2020, 2021], ascending=True)
    first_spend = result["dataframe"][1][-1]
    second_spend = result["dataframe"][2][-1]
    assert first_spend <= second_spend

    # Test case 25: Test company filter
    result = vendor_spend(sample_data, years=[2020, 2021], COMPANY="Olam")
    assert "Olam" in result["narrative"]

    # Test case 26: Test topN functionality
    result = vendor_spend(sample_data, years=[2020, 2021], topN=1)
    assert len(result["dataframe"]) == 3  # Header + 1 row

    # Test case 27: Test quantity with material description
    result = vendor_spend(sample_data, years=[2020, 2021], quantity=True, mat_desc="Mat1")
    assert "Quantity Units" in str(result["dataframe"]) and "Quantity" in str(result["dataframe"])

    # Test case 28: Test with empty month list
    result = vendor_spend(sample_data, years=[2020, 2021], month=[])
    assert result is not None

    # Test case 29: Test multiple filter combinations
    result = vendor_spend(sample_data, 
                         years=[2020, 2021],
                         country="US",
                         BU="BU1",
                         COMPANY="Olam",
                         SBU="SBU1",
                         profit_center="PC1")
    assert all(x in result["narrative"] for x in ["US", "BU1", "Olam", "SBU1", "PC1"])

    # Test case 30: Test with list inputs
    result = vendor_spend(sample_data,
                         years=[2020, 2021],
                         supplier_names=["Vendor1", "Vendor2"],
                         profit_center=["PC1", "PC2"],
                         mat_desc=["Mat1", "Mat2"])
    assert result is not None

    #test for if len(years) == 1 and years[0] == current_year and df2.empty and not month and not quarter
    result = vendor_spend(sample_data, years=[2024], grouping=["YEAR"], ascending=True)
    assert 'SUPPLIER' in result["narrative"] and 'YEAR' in result["narrative"] and 'SPEND_USD' in result["narrative"]
    assert result["dataframe"]==[['Supplier','Year','Spend in USD'],['VENDOR1',2023,15000]]

    #test for multi company,sbu,pc
    result = vendor_spend(sample_data, years=[2020,2021], grouping=["YEAR", "COMPANY", "SBU", "PROFIT_CENTER"], COMPANY=["Olam Agri", "Olam Agri2"], SBU=["SBU1","SBU2"], profit_center=["PC1","PC2"],ascending=True)
    assert "['Olam Agri', 'Olam Agri2'] for ['PC1', 'PC2'] for ['SBU1', 'SBU2']" in result["narrative"]
    assert result["dataframe"]==[['Company','Profit Center','Sub Business Unit','Supplier','Year','Spend in USD']]

    #test for month!=[]
    result = vendor_spend(sample_data, month=1, grouping=["MONTH","BUSINESS_UNIT"],BU=["BU1","BU2"])
    assert "Total spend for January  for ['BU1', 'BU2']2024 is 0.0 M USD" in result["narrative"]
    assert result["dataframe"]==[['Business Unit','Supplier','Year','Month',  'Spend in USD']]

    #test for growth is true but growth_quarter is false
    result = vendor_spend(sample_data, month=[1,2], grouping=["MONTH"],growth=True)
    assert "MOM_CHANGE" in result["narrative"]
    assert result["dataframe"]==[['Supplier','Year','Month', 'Spend in USD', 'Month on Month Change%']]

    #growth is true and month=[] and growth_quarter=False
    sample_data['DAY'] = [1, 2, 3, 4, 5]*10
    result = vendor_spend(sample_data, years=[2020,2021,2024], month=[],mat_desc=['Mat1'],grouping=["YEAR","MONTH","MATERIAL_DESCRIPTION"], growth=True)
    assert "MONTH" not in result["narrative"]
    assert 'Year on Year Change%' in str(result["dataframe"])



def test_unit_price(sample_data):
    # Test 1: Basic functionality
    result = unit_price(sample_data, years=[2020])
    assert result["table_empty"] == 0
    assert "UNIT_PRICE" in result["narrative"]

    # Test 2: Multiple years
    result = unit_price(sample_data, years=[2020, 2021],mat_desc=["Mat1"])
    assert len(result["dataframe"]) > 2
    assert "2021" in result["narrative"] and "2020" in result["narrative"]

    # Test 3: Country filtering - single country
    result = unit_price(sample_data, years=[2020], country="US")
    assert "United States" in result["narrative"]
    assert result["dataframe"]==[['Country', 'Year', 'Spend in USD', 'Quantity', 'Avg Unit Price in USD'], ['United States', 2020, 5000, 5000, 1.0]]

    # Test 4: Country filtering - multiple countries
    result = unit_price(sample_data, years=[2020], country=["US", "IN"])
    assert "US" in result["narrative"] and 'IN' in result["narrative"]
    #assert all(row[2] in ["US", "IN"] for row in result["dataframe"][1:])

    # Test 5: Business Unit filtering - single BU
    result = unit_price(sample_data, years=[2020], BU="BU1")
    assert "BU1" in result["narrative"]
    #assert all(row[3] == "BU1" for row in result["dataframe"][1:])

    # Test 6: Business Unit filtering - multiple BUs
    result = unit_price(sample_data, years=[2020], BU=["BU1", "BU2"])
    assert "BU1" in result["narrative"] and "BU2" in result["narrative"]
    #assert all(row[3] in ["BU1", "BU2"] for row in result["dataframe"][1:])

    # Test 7: Company filtering
    result = unit_price(sample_data, years=[2020], COMPANY="Olam")
    assert "Olam" in result["narrative"]

    # Test 8: Profit Center filtering - single
    result = unit_price(sample_data, years=[2020], profit_center="PC1")
    assert "PC1" in result["narrative"]

    # Test 9: Profit Center filtering - multiple
    result = unit_price(sample_data, years=[2020], profit_center=["PC1", "PC2"])
    assert "PC1" in result["narrative"]

    # Test 10: SBU filtering - single
    result = unit_price(sample_data, years=[2020], SBU="SBU1")
    assert "SBU1" in result["narrative"]

    # Test 11: SBU filtering - multiple
    result = unit_price(sample_data, years=[2020], SBU=["SBU1", "SBU2"])
    assert any("SBU" in str(row) for row in result["dataframe"])

    # Test 12: Source filtering - single
    result = unit_price(sample_data, years=[2020], source="Source1")
    assert "Source1" in result["narrative"]

    # Test 13: Source filtering - multiple
    result = unit_price(sample_data, years=[2020], source=["Source1", "Source2"])
    assert any("Source" in str(row) for row in result["dataframe"])

    # Test 14: Material Description filtering - single
    result = unit_price(sample_data, years=[2020], mat_desc="Mat1")
    assert "Mat1" in result["narrative"]

    # Test 15: Material Description filtering - multiple
    result = unit_price(sample_data, years=[2020], mat_desc=["Mat1", "Mat2"])
    assert any("Mat" in str(row) for row in result["dataframe"])

    # Test 16: Local currency
    result = unit_price(sample_data, years=[2020], local_currency=True)
    assert "SPEND_LOCAL_CURRENCY" in result["narrative"]

    # Test 17: Specific currency
    result = unit_price(sample_data, years=[2020], local_currency=True, currency="USD")
    assert "USD" in result["narrative"]

    # Test 18: Category filtering
    result = unit_price(sample_data, years=[2020], cat_level=1, cat_val="Cat1")
    assert "Cat1" in result["narrative"]

    # Test 19: Month filtering - single month
    result = unit_price(sample_data, years=[2020], month=[1])
    assert "January" in result["narrative"]

    # Test 20: Month filtering - multiple months
    result = unit_price(sample_data, years=[2020], month=[1, 2])
    assert all(month in result["narrative"] for month in ["January", "February"])

    # Test 21: Quarter filtering
    result = unit_price(sample_data, years=[2020], quarter=["Q1"])
    assert "Q1" in str(result["dataframe"])

    # Test 22: Growth calculation
    result = unit_price(sample_data, years=[2020, 2021],grouping=["YEAR","MATERIAL_DESCRIPTION"], mat_desc=["Mat1","Mat2"],growth=True)
    assert "YOY_CHANGE" in result["narrative"]
    assert result["dataframe"][0] ==['Material Description','Year',  'Spend in USD',"Quantity","Quantity Units",'Avg Unit Price in USD','Year on Year Change%']

    # Test 23: Quarter growth calculation
    result = unit_price(sample_data, years=[2020, 2021], month=[1,2],growth=True, growth_quarter=True, quarter=["Q1"],grouping='YEAR')
    assert 'Quarter on quarter Change%' in str(result["dataframe"])

    # Test 24: Empty result handling
    result = unit_price(sample_data, years=[2018])  # Non-existent year
    assert result["table_empty"] == 1

    # Test 25: Ascending order
    result = unit_price(sample_data, years=[2020], ascending=True)
    unit_prices = [row[-1] for row in result["dataframe"][1:]]
    assert all(unit_prices[i] <= unit_prices[i+1] for i in range(len(unit_prices)-1))

    # Test 26: Current year handling
    current_year = datetime.now().year
    result = unit_price(sample_data, years=[current_year])
    assert result is not None

    # Test 27: Multiple grouping
    result = unit_price(sample_data, years=[2020], grouping=["COUNTRY", "BUSINESS_UNIT"])
    #assert all(col in str(result["dataframe"]) for col in ["COUNTRY", "BUSINESS_UNIT"])

    # Test 28: Values parameter
    result = unit_price(sample_data, years=[2020], values=["SPEND_USD"])
    assert "Spend in USD" in str(result["dataframe"])

    # Test 29: Empty month list with growth
    result = unit_price(sample_data, years=[2020, 2021], growth=True, month=[],grouping=["YEAR","MONTH","MATERIAL_DESCRIPTION"],mat_desc=['Mat1'])
    assert result is not None

    # Test 30: Month-over-month growth
    result = unit_price(sample_data, years=[2020], month=[1, 2], growth=True)
    assert 'Month on Month Change%' in str(result["dataframe"])

    # Test 31: growth is true and month=[] and growth_quarter=False
    result = unit_price(sample_data, years=[2020,2021], month=[],mat_desc=['Mat1'],grouping=["YEAR","MONTH","MATERIAL_DESCRIPTION"], growth=True)
    assert 'Year on Year Change%' in str(result["dataframe"])

    # Test 32
    sample_data['DAY'] = [1, 2, 3, 4, 5]*10
    result = unit_price(sample_data, years=[2020,2021,2024], month=[1,2],mat_desc=['Mat1'],grouping=["YEAR","MONTH","MATERIAL_DESCRIPTION"], growth=True)
    assert "MONTH" in result["narrative"]
    assert 'Month on Month Change%' in str(result["dataframe"])

    #test for multi company,sbu,pc
    result = unit_price(sample_data, years=[2020,2021], grouping=["YEAR", "COMPANY", "SBU", "PROFIT_CENTER"], COMPANY=["Olam Agri", "Olam Agri2"], SBU=["SBU1","SBU2"], profit_center=["PC1","PC2"],ascending=True)
    assert "['Olam Agri', 'Olam Agri2'] for ['PC1', 'PC2'] for ['SBU1', 'SBU2']" in result["narrative"]
    assert result["dataframe"]==[['Company','Profit Center','Sub Business Unit','Year','Spend in USD','Quantity','Avg Unit Price in USD']]

    #test for month!=[]
    result = unit_price(sample_data, month=1, grouping="MONTH",BU=["BU1","BU2"])
    assert "Unit Price for January  for ['BU1', 'BU2']" in result["narrative"]
    assert result["dataframe"]==[['Business Unit','Year','Month',  'Spend in USD','Quantity','Avg Unit Price in USD']]

    sample_data['DAY'] = [1, 2, 3, 4, 5]*10
    result = unit_price(sample_data, years=[2020,2021,2024], month=[],BU=['BU1'],country=['US'],COMPANY=['Olam'],mat_desc=['Mat1'],profit_center=['PC1'],grouping='COMPANY', growth=True)
    assert "COMPANY" in result["narrative"] and "BUSINESS_UNIT" in result["narrative"] and "PC_DESCRIPTION" in result["narrative"] and "COUNTRY" in result["narrative"] and "MATERIAL_DESCRIPTION" in result["narrative"]
    