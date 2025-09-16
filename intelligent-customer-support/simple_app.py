"""
Simple FastAPI application for testing.
"""

from fastapi import FastAPI
import uvicorn

app = FastAPI(title="Simple Customer Support API", version="1.0.0")

@app.get("/")
def read_root():
    return {"message": "Customer Support API is running!"}

@app.get("/health")
def health_check():
    return {"status": "healthy", "message": "All systems operational"}

@app.post("/query")
def simple_query(query: dict):
    return {
        "response": f"Thank you for your query: '{query.get('content', '')}'. Our AI agents are being set up and will respond soon!",
        "status": "received"
    }

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
