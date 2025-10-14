from fastapi import HTTPException
from msal.oauth2cli.oidc import decode_id_token
import os
import base64
import json
import time
 
#**************************************Authentication Function**************************************
def get_current_user(token, flag=None):
    """Function to validate and decode the token.
    Args:
        token (str): The token to validate and decode.
    Returns:
        str: The email of the current user.
    """
 
    credentials_exception = HTTPException(status_code=401, detail="Invalid Token or Un-Authenticated User",headers={"WWW-Authenticate": "Bearer"})
    UserNotFoundException = HTTPException(status_code=401, detail="unique_name not available in access token")
    IncorrectClientException = HTTPException(status_code=401, detail="Client-ID is incorrect")
    TokenExpiredException = HTTPException(status_code=401, detail="Token has expired")
 
    try:
        # Split the token into parts
        header_part, payload_part, signature_part = token.split('.')
 
        # Decode the header
        header_json = base64.urlsafe_b64decode(header_part + "==").decode('utf-8')
        header = json.loads(header_json)
        alg = header.get("alg")
        print("Algorithm used:", alg)
 
        # Check alg = RSA256
        if alg != "RS256":
            raise credentials_exception
               
        decoded_token = decode_id_token(id_token=token)
        env = os.getenv("LOCAL_ENV_FLAG")
        if env == "LOCAL":
            pass
        else:
            # Check token expiration
            exp = decoded_token.get("exp")
            print("exp", exp)
            print("time.time()", int(time.time()))
            if exp is None or exp < time.time():
                raise TokenExpiredException
               
        # get the user_mail, name and appid from the payload:
        email = decoded_token.get("unique_name")
        name = decoded_token.get("name")
        clientid = decoded_token.get("appid")
        if email is None:
            raise UserNotFoundException
        # Uncomment after frontend dev deployment:
        if clientid != os.getenv("CLIENT_ID"):
            raise IncorrectClientException
           
    except Exception as e:
        raise e
    if flag==1:
        return email,name
    else:
        return email