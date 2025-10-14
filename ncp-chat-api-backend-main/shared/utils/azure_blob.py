import os
import io
import pandas as pd
from secrets import token_bytes
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend
from azure.storage.blob import ContainerClient, BlobBlock
from shared.utils.custom_logger import logger
from datetime import datetime
import math
import base64

class ProbotBlobHandler:
    _container_client = None  # Singleton container client

    def __init__(self, container_sas_url: str, encryption_key: bytes):
        assert len(encryption_key) == 32, "Encryption key must be 256 bits (32 bytes)"
        if not ProbotBlobHandler._container_client:
            ProbotBlobHandler._container_client = ContainerClient.from_container_url(container_sas_url)
        self.container_client = ProbotBlobHandler._container_client
        self.encryption_key = encryption_key

    def _encrypt_data(self, data: bytes) -> bytes:
        iv = token_bytes(16)
        cipher = Cipher(algorithms.AES(self.encryption_key), modes.CFB(iv), backend=default_backend())
        encryptor = cipher.encryptor()
        encrypted = encryptor.update(data) + encryptor.finalize()
        return iv + encrypted  # Prepend IV

    def _decrypt_data(self, encrypted_data: bytes) -> bytes:
        iv = encrypted_data[:16]
        encrypted_body = encrypted_data[16:]
        cipher = Cipher(algorithms.AES(self.encryption_key), modes.CFB(iv), backend=default_backend())
        decryptor = cipher.decryptor()
        return decryptor.update(encrypted_body) + decryptor.finalize()

    def _load_parquet_from_bytes(self, decrypted_bytes: bytes) -> pd.DataFrame:
        return pd.read_parquet(io.BytesIO(decrypted_bytes), engine='pyarrow')

    def _convert_df_to_parquet_bytes(self, df: pd.DataFrame, compression: str = 'snappy') -> bytes:
        buffer = io.BytesIO()
        df.to_parquet(buffer, engine='pyarrow', compression=compression, index=False)
        return buffer.getvalue()
    
    def _delete_file(self, blob_path: str):
        blob_client = self.container_client.get_blob_client(blob_path)
        if blob_client.exists():
            blob_client.delete_blob()
            logger.info(f"Deleted file: {blob_path}")
        else:
            logger.info(f"File: {blob_path} not found or alraedy deleted")

    def upload_encrypted_parquet(self, df: pd.DataFrame, env_name: str, user_id: str, filename: str):
        # Convert & compress
        parquet_bytes = self._convert_df_to_parquet_bytes(df, compression='snappy')
        print(f"📦 Compressed Parquet size: {len(parquet_bytes) / 1024:.2f} KB")

        # Encrypt
        encrypted_bytes = self._encrypt_data(parquet_bytes)
        print(f"🔐 Encrypted size: {len(encrypted_bytes) / 1024:.2f} KB")

        # Stream for upload
        stream = io.BytesIO(encrypted_bytes)

        blob_path = f"PROBOT/USER_DATA_STORE/{env_name}/{user_id}/{filename}"
        blob_client = self.container_client.get_blob_client(blob_path)

        try:
            # Break encrypted_bytes into chunks and upload as blocks
            block_size = 10 * 1024 * 1024  # 100MB per block
            total_blocks = math.ceil(len(encrypted_bytes) / block_size)
            block_ids = []

            print(f"🚀 Uploading in {total_blocks} blocks of {block_size // (1024 * 1024)}MB each...")

            for i in range(total_blocks):
                start = i * block_size
                end = min((i + 1) * block_size, len(encrypted_bytes))
                block_data = encrypted_bytes[start:end]
                block_id = base64.b64encode(f"block{i:07}".encode()).decode()

                blob_client.stage_block(block_id=block_id, data=block_data)
                block_ids.append(BlobBlock(block_id=block_id))

            # Commit the blocks
            blob_client.commit_block_list(block_ids)
            print(f"✅ Block blob upload successful: {blob_path}")            
        except Exception as e:
            print(f"❌ Upload failed: {str(e)}")
            raise

    def download_and_decrypt_parquet(self, env_name: str, user_id: str, filename: str, curr_date: str) -> pd.DataFrame:
        try:
            blob_path = f"PROBOT/USER_DATA_STORE/{env_name}/{user_id}/{filename}"
            blob_client = self.container_client.get_blob_client(blob_path)

            if not blob_client.exists():
                raise FileNotFoundError(f"Blob not found at: {blob_path}")

            encrypted_bytes = blob_client.download_blob().readall()
            decrypted_bytes = self._decrypt_data(encrypted_bytes)
            df = self._load_parquet_from_bytes(decrypted_bytes)
            logger.info(f"Download and decryption successful: {blob_path}")
            return {
                "transaction": True,
                "vendor_baseline_data": df,
                "refresh_date": curr_date,
            }
        except Exception as e:
            logger.error(f"Error in download_and_decrypt_parquet: {str(e)}")
            return {
                "transaction": False,
                "message": "User Parquet file not present in the Blob path"
                }

    def check_for_file(self, env_name: str, user_id: str, filename: str) -> bool:
        blob_path = f"PROBOT/USER_DATA_STORE/{env_name}/{user_id}/{filename}"
        blob_client = self.container_client.get_blob_client(blob_path)
        return blob_client.exists()

    def list_files_in_folder(self, env_name: str, user_id: str) -> list:
        folder_path = f"PROBOT/USER_DATA_STORE/{env_name}/{user_id}/"
        blobs = self.container_client.list_blobs(name_starts_with=folder_path)
        return [blob.name for blob in blobs]
    
    def delete_files(self, env_name: str, user_id: str, files: list):
        response = {}
        for filepath in files:
            del_response = self._delete_file(filepath)
            response[filepath] = del_response
        return response
