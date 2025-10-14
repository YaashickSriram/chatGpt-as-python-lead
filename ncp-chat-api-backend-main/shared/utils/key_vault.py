from azure.identity import ManagedIdentityCredential
from azure.keyvault.secrets import SecretClient
import os

# Configure KeyVault URI
# keyvault_uri = f"https://oai-kvt-dev-4001.vault.azure.net/"
keyvault_uri = os.getenv("KEVAULT_URL")
mi_client_id = os.getenv("MI_CLIENT_ID")

def get_keyvault_secret(secret_name):
    """Retrieves a secret from Azure Key Vault using Managed Identity.

    Args:
        secret_name (str): The name of the secret to retrieve.

    Returns:
        str: The value of the secret.
    """
    # Setup the SecretClient to query the KeyVault
    credential = ManagedIdentityCredential(client_id=mi_client_id)
    client = SecretClient(vault_url=keyvault_uri, credential=credential)
    # retrieve secrets from Key Vault
    secret_value = client.get_secret(secret_name).value
    return(secret_value)