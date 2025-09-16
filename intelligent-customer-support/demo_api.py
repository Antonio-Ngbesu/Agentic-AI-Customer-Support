"""
Demo FastAPI application for Customer Support System.
Works without Azure dependencies for initial testing.
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, Dict, Any
import time
import uuid
from datetime import datetime

# Simple models for demo
class DemoQuery(BaseModel):
    content: str
    customer_id: Optional[str] = None
    session_id: Optional[str] = None

class DemoResponse(BaseModel):
    conversation_id: str
    response: str
    confidence: float
    processing_time_ms: float

# Create FastAPI app
app = FastAPI(
    title="Customer Support Demo API",
    description="Demo version of the Intelligent Customer Support System",
    version="1.0.0-demo"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

# In-memory storage for demo
conversations = {}

@app.get("/")
def read_root():
    return {
        "name": "Customer Support Demo API",
        "version": "1.0.0-demo",
        "status": "running",
        "docs": "/docs"
    }

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "version": "1.0.0-demo"
    }

@app.post("/query", response_model=DemoResponse)
def process_query(query: DemoQuery):
    """Process a customer query with demo responses."""
    start_time = time.time()
    
    # Generate conversation ID
    conversation_id = str(uuid.uuid4())
    
    # Simple demo responses based on keywords
    content_lower = query.content.lower()
    
    if "order" in content_lower and "status" in content_lower:
        response = "I can help you check your order status. Your order #12345 is currently being processed and will be shipped within 24 hours. You'll receive a tracking number via email once it's dispatched."
        confidence = 0.92
    elif "return" in content_lower or "refund" in content_lower:
        response = "I understand you'd like to process a return. Our return policy allows returns within 30 days of purchase. I can start the return process for you - please provide your order number."
        confidence = 0.88
    elif "billing" in content_lower or "payment" in content_lower:
        response = "I'm here to help with your billing inquiry. Could you please provide more details about the specific billing issue you're experiencing?"
        confidence = 0.85
    elif "technical" in content_lower or "support" in content_lower:
        response = "I'll help you with your technical issue. Based on your description, here are some troubleshooting steps: 1) Try restarting the application 2) Clear your browser cache 3) Check your internet connection. If the issue persists, I can escalate this to our technical team."
        confidence = 0.87
    else:
        response = f"Thank you for contacting customer support. I understand you're asking about: '{query.content}'. While I'm setting up my full capabilities, I can help you with orders, returns, billing, and technical support. Could you please provide more specific details about how I can assist you today?"
        confidence = 0.75
    
    processing_time = (time.time() - start_time) * 1000
    
    # Store conversation
    conversations[conversation_id] = {
        "id": conversation_id,
        "customer_query": query.content,
        "response": response,
        "timestamp": datetime.utcnow().isoformat(),
        "customer_id": query.customer_id,
        "session_id": query.session_id
    }
    
    return DemoResponse(
        conversation_id=conversation_id,
        response=response,
        confidence=confidence,
        processing_time_ms=processing_time
    )

@app.get("/conversations/{conversation_id}")
def get_conversation(conversation_id: str):
    """Get a specific conversation."""
    if conversation_id not in conversations:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conversations[conversation_id]

@app.get("/conversations")
def list_conversations():
    """List all conversations."""
    return {
        "conversations": list(conversations.values()),
        "total": len(conversations)
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
