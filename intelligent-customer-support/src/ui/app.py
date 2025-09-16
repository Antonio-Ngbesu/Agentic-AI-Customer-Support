"""
Streamlit frontend for the Customer Support Agent System.
"""

import streamlit as st
import requests
import json
import uuid
from datetime import datetime
from typing import Dict, Any, Optional

# Configuration
API_BASE_URL = "http://localhost:8000"

# Page configuration
st.set_page_config(
    page_title="Customer Support Agent",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
.main-header {
    font-size: 2.5rem;
    color: #1f77b4;
    text-align: center;
    margin-bottom: 2rem;
}

.chat-message {
    padding: 1rem;
    margin: 0.5rem 0;
    border-radius: 0.5rem;
    border-left: 4px solid;
}

.user-message {
    background-color: #e8f4fd;
    border-left-color: #1f77b4;
}

.agent-message {
    background-color: #f0f8f0;
    border-left-color: #28a745;
}

.escalated-message {
    background-color: #fff3cd;
    border-left-color: #ffc107;
}

.metrics-card {
    background-color: #f8f9fa;
    padding: 1rem;
    border-radius: 0.5rem;
    border: 1px solid #dee2e6;
    margin: 0.5rem 0;
}

.status-healthy {
    color: #28a745;
    font-weight: bold;
}

.status-unhealthy {
    color: #dc3545;
    font-weight: bold;
}

.confidence-high {
    color: #28a745;
}

.confidence-medium {
    color: #ffc107;
}

.confidence-low {
    color: #dc3545;
}
</style>
""", unsafe_allow_html=True)


def get_session_id() -> str:
    """Get or create session ID."""
    if 'session_id' not in st.session_state:
        st.session_state.session_id = str(uuid.uuid4())
    return st.session_state.session_id


def get_conversation_id() -> str:
    """Get or create conversation ID."""
    if 'conversation_id' not in st.session_state:
        st.session_state.conversation_id = str(uuid.uuid4())
    return st.session_state.conversation_id


def initialize_session_state():
    """Initialize session state variables."""
    if 'messages' not in st.session_state:
        st.session_state.messages = []
    if 'api_status' not in st.session_state:
        st.session_state.api_status = None


def check_api_health() -> Dict[str, Any]:
    """Check API health status."""
    try:
        response = requests.get(f"{API_BASE_URL}/health", timeout=5)
        return response.json()
    except Exception as e:
        return {"status": "unhealthy", "error": str(e)}


def get_api_metrics() -> Optional[Dict[str, Any]]:
    """Get API metrics."""
    try:
        response = requests.get(f"{API_BASE_URL}/metrics", timeout=5)
        return response.json()
    except Exception as e:
        st.error(f"Failed to get metrics: {e}")
        return None


def send_query(query: str) -> Dict[str, Any]:
    """Send query to the API."""
    try:
        payload = {
            "content": query,
            "conversation_id": get_conversation_id(),
            "session_id": get_session_id(),
            "context": {}
        }
        
        response = requests.post(
            f"{API_BASE_URL}/query",
            json=payload,
            timeout=30
        )
        
        return response.json()
        
    except Exception as e:
        return {
            "response": f"Error: {str(e)}",
            "status": "error",
            "confidence": 0.0,
            "escalated": False,
            "processing_time_ms": 0
        }


def display_message(message: Dict[str, Any], is_user: bool = False):
    """Display a chat message."""
    if is_user:
        st.markdown(f"""
        <div class="chat-message user-message">
            <strong>You:</strong> {message['content']}
        </div>
        """, unsafe_allow_html=True)
    else:
        confidence = message.get('confidence', 0.0)
        escalated = message.get('escalated', False)
        
        # Determine confidence color
        if confidence >= 0.8:
            confidence_class = "confidence-high"
        elif confidence >= 0.5:
            confidence_class = "confidence-medium"
        else:
            confidence_class = "confidence-low"
        
        # Determine message style
        message_class = "escalated-message" if escalated else "agent-message"
        
        escalation_info = ""
        if escalated:
            escalation_info = f"<br><small><em>⚠️ Escalated: {message.get('escalation_reason', 'Requires human attention')}</em></small>"
        
        st.markdown(f"""
        <div class="chat-message {message_class}">
            <strong>Support Agent:</strong> {message['response']}<br>
            <small>Confidence: <span class="{confidence_class}">{confidence:.2f}</span> | 
            Processing time: {message.get('processing_time_ms', 0):.0f}ms</small>
            {escalation_info}
        </div>
        """, unsafe_allow_html=True)


def display_sidebar():
    """Display sidebar with system information."""
    with st.sidebar:
        st.header("🔧 System Status")
        
        # Health check
        health = check_api_health()
        status = health.get('status', 'unknown')
        
        if status == 'healthy':
            st.markdown('<p class="status-healthy">✅ System Healthy</p>', unsafe_allow_html=True)
        else:
            st.markdown('<p class="status-unhealthy">❌ System Issues</p>', unsafe_allow_html=True)
            if 'error' in health:
                st.error(f"Error: {health['error']}")
        
        # Metrics
        st.header("📊 Metrics")
        metrics = get_api_metrics()
        
        if metrics:
            col1, col2 = st.columns(2)
            
            with col1:
                st.metric("Total Conversations", metrics.get('total_conversations', 0))
                st.metric("Avg Response Time", f"{metrics.get('average_response_time_ms', 0):.0f}ms")
            
            with col2:
                st.metric("Accuracy Rate", f"{metrics.get('accuracy_rate', 0):.1%}")
                st.metric("Uptime", f"{metrics.get('uptime_percentage', 0):.1f}%")
        
        # Session information
        st.header("🔗 Session Info")
        st.text(f"Session ID: {get_session_id()[:8]}...")
        st.text(f"Conversation ID: {get_conversation_id()[:8]}...")
        
        # Reset conversation
        if st.button("🔄 New Conversation"):
            st.session_state.conversation_id = str(uuid.uuid4())
            st.session_state.messages = []
            st.rerun()
        
        # Example queries
        st.header("💡 Example Queries")
        example_queries = [
            "What's the status of my order #ORD123456?",
            "I need help with returning a product",
            "How do I reset my password?",
            "I'm having trouble with my billing",
            "Can you tell me about your laptop specifications?",
            "I want to speak to a manager about my terrible experience"
        ]
        
        for query in example_queries:
            if st.button(query, key=f"example_{hash(query)}"):
                st.session_state.user_input = query


def main():
    """Main application."""
    initialize_session_state()
    
    # Header
    st.markdown('<h1 class="main-header">🤖 Intelligent Customer Support Agent</h1>', unsafe_allow_html=True)
    
    # Sidebar
    display_sidebar()
    
    # Main chat interface
    st.header("💬 Chat Interface")
    
    # Display chat history
    for message in st.session_state.messages:
        if message['type'] == 'user':
            display_message(message, is_user=True)
        else:
            display_message(message, is_user=False)
    
    # Query input
    st.header("✍️ Ask a Question")
    
    # Check if we have a preset query from sidebar
    default_query = st.session_state.get('user_input', '')
    if default_query:
        # Clear the preset query
        st.session_state.user_input = ''
    
    user_query = st.text_area(
        "Enter your question or describe your issue:",
        value=default_query,
        height=100,
        placeholder="e.g., What's the status of my order #12345?"
    )
    
    col1, col2, col3 = st.columns([1, 1, 2])
    
    with col1:
        send_button = st.button("📤 Send Query", type="primary")
    
    with col2:
        clear_button = st.button("🗑️ Clear Chat")
    
    if clear_button:
        st.session_state.messages = []
        st.rerun()
    
    if send_button and user_query.strip():
        # Add user message to chat
        user_message = {
            'type': 'user',
            'content': user_query,
            'timestamp': datetime.now()
        }
        st.session_state.messages.append(user_message)
        
        # Show loading spinner
        with st.spinner("🤔 Processing your query..."):
            # Send query to API
            response = send_query(user_query)
        
        # Add agent response to chat
        agent_message = {
            'type': 'agent',
            **response,
            'timestamp': datetime.now()
        }
        st.session_state.messages.append(agent_message)
        
        # Rerun to update the chat
        st.rerun()
    
    elif send_button and not user_query.strip():
        st.warning("Please enter a query before sending.")
    
    # Advanced features
    with st.expander("🔧 Advanced Features"):
        st.subheader("Conversation Analysis")
        
        if st.session_state.messages:
            agent_messages = [msg for msg in st.session_state.messages if msg['type'] == 'agent']
            
            if agent_messages:
                avg_confidence = sum(msg.get('confidence', 0) for msg in agent_messages) / len(agent_messages)
                avg_processing_time = sum(msg.get('processing_time_ms', 0) for msg in agent_messages) / len(agent_messages)
                escalation_count = sum(1 for msg in agent_messages if msg.get('escalated', False))
                
                col1, col2, col3 = st.columns(3)
                
                with col1:
                    st.metric("Average Confidence", f"{avg_confidence:.2f}")
                
                with col2:
                    st.metric("Average Processing Time", f"{avg_processing_time:.0f}ms")
                
                with col3:
                    st.metric("Escalations", escalation_count)
        
        st.subheader("Export Conversation")
        if st.button("📥 Download Chat History"):
            chat_data = {
                'session_id': get_session_id(),
                'conversation_id': get_conversation_id(),
                'messages': st.session_state.messages,
                'exported_at': datetime.now().isoformat()
            }
            
            st.download_button(
                label="Download JSON",
                data=json.dumps(chat_data, indent=2, default=str),
                file_name=f"chat_history_{get_conversation_id()[:8]}.json",
                mime="application/json"
            )
    
    # Footer
    st.markdown("---")
    st.markdown("""
    <div style="text-align: center; color: #666;">
        Powered by Azure AI Foundry | Built with ❤️ for intelligent customer support
    </div>
    """, unsafe_allow_html=True)


if __name__ == "__main__":
    main()
