import pytest
from unittest.mock import Mock, patch
from shared.utils.key_vault import get_keyvault_secret


@patch("shared.utils.key_vault.ManagedIdentityCredential")
@patch("shared.utils.key_vault.SecretClient")
def test_get_keyvault_secret_successful(mock_secret_client, mock_credential):
    """Test successful retrieval of a secret"""
    # Mock the ManagedIdentityCredential to prevent actual Azure authentication
    mock_credential.return_value = Mock()

    # Setup - configure the mock SecretClient to return a specific value
    mock_secret = Mock()
    mock_secret.value = "test-secret-value"
    mock_secret_client.return_value.get_secret.return_value = mock_secret

    # Execute the function
    result = get_keyvault_secret("test-secret-name")

    # Assert that the secret value is as expected
    assert result == "test-secret-value"
    mock_secret_client.return_value.get_secret.assert_called_once_with("test-secret-name")