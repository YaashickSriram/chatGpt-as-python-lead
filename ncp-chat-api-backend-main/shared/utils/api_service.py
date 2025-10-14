from openai import OpenAI, AzureOpenAI
import os
from dotenv import load_dotenv, find_dotenv
# from functools import lru_cache

_ = load_dotenv(find_dotenv())
# client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
client = AzureOpenAI(
            api_version=os.environ["OPENAI_API_VERSION"],
            azure_endpoint=os.environ["OPENAI_API_BASE"],
            api_key=os.environ["OPENAI_API_KEY"]
            )

# @lru_cache - ONLY FOR TESTING
def generate_openai_response(
    prompt: str,
    delay: int = 0,
    model: str = "gpt-4-32k",
    temperature: float = 0.0,
    max_tokens: int = 9000,
) -> str:
    """
    Generates a response from the OpenAI API based on the provided prompt.

    Args:
        prompt (str): The input text prompt to send to the OpenAI model.
        delay (int, optional): A delay in seconds before sending the prompt (currently unused).
        model (str, optional): The model identifier used for generating responses (default is "gpt-4-32k").
        temperature (float, optional): Controls the randomness of the response. Lower values make the response
                                       more deterministic (default is 0.0).
        max_tokens (int, optional): The maximum length of the response in tokens (default is 9000).

    Returns:
        str: The generated text response from the OpenAI API.
    """

    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=temperature,
        max_tokens=max_tokens,
        top_p=1,
        frequency_penalty=0,
        presence_penalty=0,
    )
    return response.choices[0].message.content

def generate_openai_response_4o(
    prompt: str,
    delay: int = 0,
    model: str = "gpt-4o",
    temperature: float = 0.0,
    max_tokens: int = 4096,
) -> str:
    """
    Generates a response from the OpenAI API based on the provided prompt.

    Args:
        prompt (str): The input text prompt to send to the OpenAI model.
        delay (int, optional): A delay in seconds before sending the prompt (currently unused).
        model (str, optional): The model identifier used for generating responses (default is "gpt-4-32k").
        temperature (float, optional): Controls the randomness of the response. Lower values make the response
                                       more deterministic (default is 0.0).
        max_tokens (int, optional): The maximum length of the response in tokens (default is 9000).

    Returns:
        str: The generated text response from the OpenAI API.
    """

    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=temperature,
        max_tokens=max_tokens,
        top_p=1,
        frequency_penalty=0,
        presence_penalty=0,
    )
    return response.choices[0].message.content
