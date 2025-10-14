from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import padding
import secrets  # for generating secure random bytes


def generate_key():
    """
    The Function is used to generate a one time key, which be placed in the Azure-Keyvault if not already present.
    The function Has to be called from within app.py. [Note: Keyvault edit access has to be provided]
    """
    return secrets.token_bytes(32)  # 256 bits for AES-256

def encrypt_data(key, data):
    """
    The function encrypts the data passes to it in AES (Advanced Encryption Standard).
    It provides a encrypted 'byte' object to be stored in the database.
    key: AES-256 bit Encryption Key from Azure-Keyvault
    data: 'utf-8' encoded string (sensitive data) to be encoded.
    """
    # Generate a random IV (Initialization Vector)
    iv = secrets.token_bytes(16)

    # Create a cipher object with AES in GCM mode
    cipher = Cipher(algorithms.AES(key), modes.CFB(iv), backend=default_backend())

    # Create a padder (for padding the data to block size)
    padder = padding.PKCS7(algorithms.AES.block_size).padder()

    # Encrypt the data
    encryptor = cipher.encryptor()
    encrypted_data = encryptor.update(padder.update(data) + padder.finalize()) + encryptor.finalize()

    # Return the IV and encrypted data
    return iv + encrypted_data


def decrypt_data(key, encrypted_data):
    """
    The function is used to dectypt the encrypted bytes object before returning it back to front-end
    """
    # Extract the IV from the encrypted data
    iv = encrypted_data[:16]
    data = encrypted_data[16:]

    # Create a cipher object with AES in GCM mode
    cipher = Cipher(algorithms.AES(key), modes.CFB(iv), backend=default_backend())

    # Create an unpadder (for removing the padding from decrypted data)
    unpadder = padding.PKCS7(algorithms.AES.block_size).unpadder()

    # Decrypt the data
    decryptor = cipher.decryptor()
    decrypted_data = decryptor.update(data) + decryptor.finalize()

    # Unpad the decrypted data
    unpadded_data = unpadder.update(decrypted_data) + unpadder.finalize()

    return unpadded_data

