# Base image with python-10 slim
FROM adacrprd1001.azurecr.io/base/astro-base:1.0

# Create a new user and group
RUN groupadd -r mygroup && useradd -r -g mygroup myuser

# Create a directory for the application
RUN mkdir /allyapp

# Set home directory permissions
RUN mkdir -p /home/myuser && chown myuser:mygroup /home/myuser

# Change the ownership of the directory to the new user
RUN chown myuser:mygroup /allyapp

# Set the working directory
WORKDIR /allyapp

# Change the ownership of the directory to the new user
RUN chown myuser:mygroup /allyapp

# Copy the rest of the application code
COPY . /allyapp/

# Change the ownership of the application files to the new user
RUN chown -R myuser:mygroup /allyapp

# Switch to the non-root user
USER myuser

# Set Path
ENV PATH="${PATH}:/home/myuser/.local/bin"

# Update pip and install Poetry using pip
RUN pip install --user --upgrade pip && \
    pip install --user poetry

# Enable virtualenv creation by Poetry 
RUN poetry config virtualenvs.create true
RUN poetry config virtualenvs.in-project true

# Install dependencies using Poetry
RUN poetry install --only main

# Expose the Application port:
EXPOSE 8080

# Since we are using a virtual environment, we need to specify the path to the Python executable in the virtual environment
CMD ["poetry", "run", "python", "/allyapp/app.py"]