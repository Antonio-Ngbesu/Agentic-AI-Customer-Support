"""
Test script for Phi-4 model deployment in Azure AI Foundry.
"""

import requests
import json
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def test_phi4_model():
    """Test the deployed Phi-4 model."""
    
    # Get configuration from .env
    endpoint = os.getenv('AZURE_AI_ENDPOINT')
    api_key = os.getenv('AZURE_AI_KEY')
    
    if not endpoint or not api_key:
        print("❌ Missing AZURE_AI_ENDPOINT or AZURE_AI_KEY in .env file")
        return False
    
    # Test payload for customer support
    test_payload = {
        "messages": [
            {
                "role": "system",
                "content": "You are a helpful customer support assistant. Provide clear, friendly, and helpful responses to customer inquiries."
            },
            {
                "role": "user", 
                "content": "Hi, I'm having trouble with my recent order. Can you help me check the status?"
            }
        ],
        "max_tokens": 150,
        "temperature": 0.7
    }
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}"
    }
    
    try:
        print("🚀 Testing Phi-4 model deployment...")
        print(f"📡 Endpoint: {endpoint}")
        
        response = requests.post(endpoint, headers=headers, json=test_payload, timeout=30)
        
        if response.status_code == 200:
            result = response.json()
            print("✅ Phi-4 model is working!")
            print("📝 Response:")
            print(result.get('choices', [{}])[0].get('message', {}).get('content', 'No content'))
            return True
        else:
            print(f"❌ Error: {response.status_code}")
            print(f"Response: {response.text}")
            return False
            
    except requests.exceptions.ConnectionError:
        print("❌ Connection error. Check your endpoint URL.")
        return False
    except requests.exceptions.Timeout:
        print("❌ Request timed out. The model might be starting up.")
        return False
    except Exception as e:
        print(f"❌ Error: {str(e)}")
        return False

if __name__ == "__main__":
    print("🧪 Phi-4 Model Test")
    print("=" * 50)
    
    success = test_phi4_model()
    
    if success:
        print("\n🎉 Your Phi-4 model is ready for the customer support system!")
    else:
        print("\n🔧 Please check your .env configuration and try again.")
        print("\nMake sure you have:")
        print("1. AZURE_AI_ENDPOINT - Your model's REST endpoint URL")
        print("2. AZURE_AI_KEY - Your model's primary key")
