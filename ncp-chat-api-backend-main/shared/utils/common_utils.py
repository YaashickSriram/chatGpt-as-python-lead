import os
import requests
import json
import re

# place the frequently used common functions here.

def has_special_characters(filename, format):
    """
    Pattern [^\w\-\.&\s()\[\]{}] matches any character that is not a word character, hyphen, period, ampersand, whitespace, parentheses, square brackets, or curly braces.
    Allowed special characters: 'Blank Space', '_', '-', '.','[]','()','&'
    Args:
        filename: str - is the complete name of the uploaded file
        format: str or tuple - is the format accepted by the repective route
    """
    # Regular expression for checking special characters except underscore
    special_char_pattern = r'[^\w\-\.\&\s\(\)\[\]]'
    # Using search() from re module to find special characters in the filename
    if re.search(special_char_pattern, filename):
        return True
    elif filename.endswith(format):
        return False
    else:
        return True

def get_powerbi_access_token():
    """Generates Authentication token for Power BI:
    Inputs: tenant_id, client_id, client_secret
    Output: Access-Token"""
    tenant_id = os.getenv("TENANT_ID")

    token_url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"
    token_data = {
        'grant_type': 'client_credentials',
        'client_id': os.getenv("CLIENT_ID"),
        'client_secret': os.getenv("CLIENT_SECRET"),
        'scope': 'https://analysis.windows.net/powerbi/api/.default'
    }

    response = requests.post(token_url, data=token_data)
    # Parse JSON response and extract access token
    token_response = response.json()
    # Check if request was successful
    if response.status_code == 200:
        access_token = token_response.get('access_token')
        if access_token:
            print("Access Token generated!!!!!!!!!!!!!!!!!!!!!!!:")
            return(access_token)
        else:
            print("Access token not found in the response.")
            return(False)
    else:
        print(f"Error:{response.status_code}, {response.text}")
        return(False)
