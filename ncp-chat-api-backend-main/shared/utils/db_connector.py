import pandas as pd


def load_db() -> pd.DataFrame:
    """
    Loads expenditure data from a baseline CSV file into a DataFrame.

    This function reads a CSV file that contains general expenditure data, structured with multiple
    financial and categorical columns, and returns it as a pandas DataFrame.

    Returns:
        pd.DataFrame: A DataFrame containing the expenditure data.
    """
    db = pd.read_csv("./ncp_services/assets/data/spend_baseline.csv")
    return db


def load_vendor_db() -> pd.DataFrame:
    """
    Loads vendor-specific expenditure data from a baseline CSV file into a DataFrame.

    This function reads a CSV file specifically focusing on vendor-related expenditure data,
    structured to include vendor names and their financial transactions, and returns it as a
    pandas DataFrame.

    Returns:
        pd.DataFrame: A DataFrame containing vendor-specific expenditure data.
    """
    db = pd.read_csv("./ncp_services/assets/data/vendor_spend_baseline.csv")
    return db


# #### NOTE: This is a temp solution to address intercompany procurement for the Fertilizer category
# def load_fertilizer_breakdown() -> pd.DataFrame:
#     """
#     Loads a breakdown of fertilizer expenditures from a CSV file into a DataFrame.

#     This function reads a CSV file that details expenditures specifically related to fertilizers,
#     categorized by various types and their usage metrics, and returns it as a pandas DataFrame.

#     Returns:
#         pd.DataFrame: A DataFrame containing detailed fertilizer expenditure data.
#     """
#     db = pd.read_csv("./ncp_services/assets/data/fertilizer_breakdown.csv")
#     return db
