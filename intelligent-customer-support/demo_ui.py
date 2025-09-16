"""
Demo Streamlit UI for Customer Support System.
Works with the demo API for initial testing.
"""

import streamlit as st
import requests
import json
from datetime import datetime
import time

# Page configuration
st.set_page_config(
    page_title="Customer Support Demo",
    page_icon="🎧",
    layout="wide",
    initial_sidebar_state="expanded"
)

# API configuration
API_BASE_URL = "http://localhost:8000"

def call_api(endpoint, method="GET", data=None):
    """Make API calls with error handling."""
    try:
        url = f"{API_BASE_URL}{endpoint}"
        if method == "POST":
            response = requests.post(url, json=data, timeout=30)
        else:
            response = requests.get(url, timeout=30)
        
        if response.status_code == 200:
            return response.json(), None
        else:
            return None, f"API Error: {response.status_code} - {response.text}"
    except requests.exceptions.ConnectionError:
        return None, "Cannot connect to API. Make sure the demo API server is running on http://localhost:8000"
    except requests.exceptions.Timeout:
        return None, "Request timed out. Please try again."
    except Exception as e:
        return None, f"Error: {str(e)}"

def main():
    """Main Streamlit application."""
    
    # Title and description
    st.title("🎧 Intelligent Customer Support Demo")
    st.markdown("---")
    st.markdown("**Demo Version** - Showcasing AI-powered customer support capabilities")
    
    # Sidebar
    with st.sidebar:
        st.header("Demo Information")
        st.info("""
        This is a demo version of the Intelligent Customer Support Agent System.
        
        **Features Demonstrated:**
        - Real-time chat interface
        - AI-powered responses
        - Query processing
        - Conversation history
        
        **Try asking about:**
        - Order status
        - Returns and refunds
        - Billing questions
        - Technical support
        """)
        
        # API health check
        st.subheader("System Status")
        health_data, health_error = call_api("/health")
        if health_data:
            st.success("✅ API Connected")
            st.json(health_data)
        else:
            st.error(f"❌ API Connection Failed")
            st.error(health_error)
    
    # Main interface
    col1, col2 = st.columns([2, 1])
    
    with col1:
        st.subheader("💬 Customer Support Chat")
        
        # Initialize chat history
        if "messages" not in st.session_state:
            st.session_state.messages = []
            st.session_state.messages.append({
                "role": "assistant",
                "content": "Hello! I'm your AI customer support assistant. How can I help you today?",
                "timestamp": datetime.now()
            })
        
        # Display chat messages
        for message in st.session_state.messages:
            with st.chat_message(message["role"]):
                st.write(message["content"])
                if "details" in message:
                    with st.expander("View Details"):
                        st.json(message["details"])
        
        # Chat input
        if prompt := st.chat_input("Type your question here..."):
            # Add user message to chat history
            st.session_state.messages.append({
                "role": "user",
                "content": prompt,
                "timestamp": datetime.now()
            })
            
            # Display user message
            with st.chat_message("user"):
                st.write(prompt)
            
            # Get AI response
            with st.chat_message("assistant"):
                with st.spinner("Processing your request..."):
                    # Call the API
                    query_data = {
                        "content": prompt,
                        "customer_id": f"demo_user_{hash(str(st.session_state.get('session_id', 'default'))) % 10000}",
                        "session_id": str(st.session_state.get('session_id', 'demo_session'))
                    }
                    
                    response_data, error = call_api("/query", method="POST", data=query_data)
                    
                    if response_data:
                        # Display the response
                        st.write(response_data["response"])
                        
                        # Show confidence and processing time
                        col_a, col_b = st.columns(2)
                        with col_a:
                            st.metric("Confidence", f"{response_data['confidence']:.2%}")
                        with col_b:
                            st.metric("Processing Time", f"{response_data['processing_time_ms']:.1f}ms")
                        
                        # Add assistant response to chat history
                        st.session_state.messages.append({
                            "role": "assistant",
                            "content": response_data["response"],
                            "timestamp": datetime.now(),
                            "details": {
                                "conversation_id": response_data["conversation_id"],
                                "confidence": response_data["confidence"],
                                "processing_time_ms": response_data["processing_time_ms"]
                            }
                        })
                    else:
                        error_message = f"I apologize, but I'm having trouble processing your request right now. Error: {error}"
                        st.error(error_message)
                        
                        st.session_state.messages.append({
                            "role": "assistant",
                            "content": error_message,
                            "timestamp": datetime.now()
                        })
    
    with col2:
        st.subheader("📊 Session Info")
        
        # Session statistics
        user_messages = [m for m in st.session_state.messages if m["role"] == "user"]
        assistant_messages = [m for m in st.session_state.messages if m["role"] == "assistant"]
        
        st.metric("Your Questions", len(user_messages))
        st.metric("AI Responses", len(assistant_messages) - 1)  # -1 for initial greeting
        
        if st.button("🔄 Start New Conversation"):
            st.session_state.messages = []
            st.rerun()
        
        # Conversation history
        st.subheader("📝 Recent Conversations")
        conversations_data, conv_error = call_api("/conversations")
        
        if conversations_data:
            total_convs = conversations_data.get("total", 0)
            st.info(f"Total conversations in system: {total_convs}")
            
            if conversations_data.get("conversations"):
                for conv in conversations_data["conversations"][-5:]:  # Show last 5
                    with st.expander(f"🗨️ {conv.get('customer_query', 'N/A')[:50]}..."):
                        st.write(f"**Query:** {conv.get('customer_query', 'N/A')}")
                        st.write(f"**Response:** {conv.get('response', 'N/A')}")
                        st.write(f"**Time:** {conv.get('timestamp', 'N/A')}")
        else:
            st.warning("Could not load conversation history")

    # Footer
    st.markdown("---")
    st.markdown("""
    <div style='text-align: center; color: gray;'>
        <p>🤖 Intelligent Customer Support Demo v1.0.0 | Built with FastAPI + Streamlit</p>
    </div>
    """, unsafe_allow_html=True)

if __name__ == "__main__":
    main()
