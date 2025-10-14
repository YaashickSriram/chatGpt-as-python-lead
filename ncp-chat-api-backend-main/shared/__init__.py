import os
# uncomment for local testing
from dotenv import load_dotenv

_current_dir = os.path.dirname(__file__)
# uncomment for local testing
load_dotenv(os.path.join(_current_dir, "../.env"))