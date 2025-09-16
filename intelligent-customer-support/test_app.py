#!/usr/bin/env python3
"""
Simple test file to check imports and start the server.
"""
import sys
import os

# Add the project root to Python path
project_root = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, project_root)

print(f"Python version: {sys.version}")
print(f"Python path: {sys.path}")
print(f"Current working directory: {os.getcwd()}")

try:
    import fastapi
    print("✓ FastAPI imported successfully")
except ImportError as e:
    print(f"✗ FastAPI import failed: {e}")
    sys.exit(1)

try:
    import uvicorn
    print("✓ Uvicorn imported successfully")
except ImportError as e:
    print(f"✗ Uvicorn import failed: {e}")
    sys.exit(1)

try:
    from src.models import CustomerQuery, SystemResponse
    print("✓ Models imported successfully")
except ImportError as e:
    print(f"✗ Models import failed: {e}")
    print("Trying to create a simple FastAPI app without custom models...")
    
    from fastapi import FastAPI
    app = FastAPI(title="Simple Test API")
    
    @app.get("/")
    def read_root():
        return {"message": "Hello World"}
    
    @app.get("/health")
    def health_check():
        return {"status": "healthy"}
    
    print("Starting simple FastAPI server...")
    uvicorn.run(app, host="0.0.0.0", port=8000)

print("All imports successful! Starting full application...")
