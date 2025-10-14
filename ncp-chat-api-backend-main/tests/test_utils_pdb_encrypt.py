import pytest
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import padding
from shared.utils import pdb_encrypt


def test_generate_key():
    """
    Test the generate_key function.
    """
    key = pdb_encrypt.generate_key()
    assert len(key) == 32  # Check if key length is 256 bits


def test_encrypt_data():
    """
    Test the encrypt_data function.
    """
    key = pdb_encrypt.generate_key()
    data = "This is a test string".encode("utf-8")
    encrypted_data = pdb_encrypt.encrypt_data(key, data)
    # Encrypted data should be longer due to IV and padding
    assert len(encrypted_data) > len(data)


def test_decrypt_data():
    """
    Test the decrypt_data function.
    """
    key = pdb_encrypt.generate_key()
    data = "This is a test string".encode("utf-8")
    encrypted_data = pdb_encrypt.encrypt_data(key, data)
    decrypted_data = pdb_encrypt.decrypt_data(key, encrypted_data)
    assert decrypted_data == data  # Decrypted data should be same as original data


def test_encrypt_decrypt():
    """
    Test the encrypt_data and decrypt_data functions together.
    """
    key = pdb_encrypt.generate_key()
    data = "This is a test string".encode("utf-8")
    encrypted_data = pdb_encrypt.encrypt_data(key, data)
    decrypted_data = pdb_encrypt.decrypt_data(key, encrypted_data)
    assert decrypted_data == data  # Decrypted data should be same as original data


def test_invalid_key():
    """
    Test the encrypt_data and decrypt_data functions with an invalid key.
    """
    key = pdb_encrypt.generate_key()
    data = "This is a test string".encode("utf-8")
    encrypted_data = pdb_encrypt.encrypt_data(key, data)
    invalid_key = pdb_encrypt.generate_key()  # Generate a new key
    with pytest.raises(Exception):  # Expect an exception
        pdb_encrypt.decrypt_data(invalid_key, encrypted_data)
