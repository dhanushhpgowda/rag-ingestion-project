# Use a lightweight Python image
FROM python:3.9-slim

# Set the working directory inside the container
WORKDIR /app

# Copy the requirements file first to take advantage of Docker caching
COPY requirements.txt .

# Install all the libraries
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of your project files (app.py, templates, etc.)
COPY . .

# Expose the port Flask runs on
EXPOSE 5000

# Command to run your app
CMD ["python", "app.py"]