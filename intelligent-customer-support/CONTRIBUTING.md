# Contributing to Intelligent Customer Support Agent System

We welcome contributions to this project! This document outlines the process for contributing and our development guidelines.

## 🤝 How to Contribute

### Reporting Issues

1. **Search existing issues** first to avoid duplicates
2. **Use the issue template** when creating new issues
3. **Include detailed information**:
   - Environment details (OS, Python version, Azure region)
   - Steps to reproduce the issue
   - Expected vs actual behavior
   - Relevant logs or error messages

### Suggesting Features

1. **Check the roadmap** in README.md for planned features
2. **Open a feature request** with detailed description
3. **Explain the use case** and business value
4. **Consider implementation complexity**

### Pull Requests

1. **Fork the repository**
2. **Create a feature branch**: `git checkout -b feature/amazing-feature`
3. **Follow coding standards** (see below)
4. **Add tests** for new functionality
5. **Update documentation** if needed
6. **Run all tests** and ensure they pass
7. **Submit a pull request**

## 🔧 Development Setup

### Prerequisites

- Python 3.12+
- Docker Desktop
- Azure CLI
- Git

### Local Environment

```bash
# Clone your fork
git clone https://github.com/your-username/intelligent-customer-support.git
cd intelligent-customer-support

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
pip install -r requirements-dev.txt

# Set up pre-commit hooks
pre-commit install

# Copy environment template
cp .env.example .env
# Edit .env with your configuration
```

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=src --cov-report=html

# Run specific test file
pytest tests/test_agents.py -v

# Run integration tests
pytest tests/integration/ -v
```

## 📋 Coding Standards

### Python Code Style

We use the following tools to maintain code quality:

- **Black**: Code formatting
- **Flake8**: Linting
- **MyPy**: Type checking
- **Bandit**: Security scanning

```bash
# Format code
black .

# Check linting
flake8 src/ tests/

# Type checking
mypy src/

# Security scan
bandit -r src/
```

### Code Quality Guidelines

1. **Type Hints**: Use type hints for all function parameters and return values
2. **Docstrings**: Document all classes and functions using Google-style docstrings
3. **Error Handling**: Implement proper exception handling with specific error types
4. **Logging**: Use structured logging with appropriate log levels
5. **Testing**: Maintain minimum 80% test coverage for new code

### Example Code Structure

```python
from typing import Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)


class ExampleAgent:
    """Example agent implementation.

    This class demonstrates the expected code style and structure.

    Args:
        config: Configuration dictionary
        client: Azure service client

    Attributes:
        name: Agent name
        config: Configuration settings
    """

    def __init__(self, config: Dict[str, Any], client: Optional[Any] = None):
        """Initialize the example agent."""
        self.name = "example"
        self.config = config
        self.client = client

        logger.info(f"Initialized {self.name} agent")

    async def process_query(self, query: str) -> Dict[str, Any]:
        """Process a customer query.

        Args:
            query: Customer query string

        Returns:
            Response dictionary with result and metadata

        Raises:
            ValueError: If query is empty or invalid
            ConnectionError: If Azure service is unavailable
        """
        if not query.strip():
            raise ValueError("Query cannot be empty")

        try:
            # Process the query
            result = await self._process_internal(query)

            logger.info(f"Successfully processed query", extra={
                "query_length": len(query),
                "agent": self.name
            })

            return {
                "response": result,
                "confidence": 0.95,
                "agent": self.name
            }

        except Exception as e:
            logger.error(f"Failed to process query: {e}", extra={
                "query_length": len(query),
                "agent": self.name,
                "error": str(e)
            })
            raise ConnectionError(f"Service unavailable: {e}") from e

    async def _process_internal(self, query: str) -> str:
        """Internal query processing logic."""
        # Implementation details
        return f"Processed: {query}"
```

## 🧪 Testing Guidelines

### Test Structure

```python
import pytest
from unittest.mock import Mock, patch, AsyncMock

from src.agents.example_agent import ExampleAgent


class TestExampleAgent:
    """Test suite for ExampleAgent."""

    @pytest.fixture
    def agent(self):
        """Create test agent instance."""
        config = {"model": "gpt-4o", "temperature": 0.1}
        return ExampleAgent(config)

    @pytest.mark.asyncio
    async def test_process_query_success(self, agent):
        """Test successful query processing."""
        query = "What is the status of my order?"

        result = await agent.process_query(query)

        assert result["response"] == f"Processed: {query}"
        assert result["confidence"] > 0.8
        assert result["agent"] == "example"

    @pytest.mark.asyncio
    async def test_process_query_empty_input(self, agent):
        """Test error handling for empty query."""
        with pytest.raises(ValueError, match="Query cannot be empty"):
            await agent.process_query("")

    @pytest.mark.asyncio
    async def test_process_query_service_error(self, agent):
        """Test error handling for service failures."""
        with patch.object(agent, '_process_internal', side_effect=Exception("Service error")):
            with pytest.raises(ConnectionError, match="Service unavailable"):
                await agent.process_query("test query")
```

### Test Categories

1. **Unit Tests**: Test individual components in isolation
2. **Integration Tests**: Test component interactions
3. **API Tests**: Test HTTP endpoints and responses
4. **Performance Tests**: Test response times and throughput

## 📚 Documentation

### Documentation Standards

1. **README Updates**: Update relevant sections when adding features
2. **Code Comments**: Explain complex logic and business rules
3. **API Documentation**: Update OpenAPI/Swagger documentation
4. **Architecture Diagrams**: Update diagrams for architectural changes

### Documentation Files

- `README.md`: Main project documentation
- `infrastructure/README.md`: Infrastructure and deployment guide
- `docs/`: Additional documentation and guides
- Code docstrings: Inline documentation

## 🚀 Release Process

### Version Management

We use semantic versioning (SemVer):

- **Major**: Breaking changes
- **Minor**: New features (backward compatible)
- **Patch**: Bug fixes (backward compatible)

### Release Checklist

- [ ] All tests pass
- [ ] Documentation updated
- [ ] Version bumped in relevant files
- [ ] Change log updated
- [ ] Security scan passed
- [ ] Performance benchmarks maintained

## 🔒 Security Guidelines

### Security Best Practices

1. **Secrets Management**: Never commit secrets to version control
2. **Input Validation**: Validate and sanitize all user inputs
3. **Error Handling**: Don't expose sensitive information in error messages
4. **Dependencies**: Keep dependencies updated and scan for vulnerabilities
5. **Authentication**: Implement proper authentication and authorization

### Security Scanning

```bash
# Scan for security vulnerabilities
bandit -r src/
safety check
pip-audit
```

## 📞 Getting Help

### Communication Channels

1. **GitHub Issues**: For bugs and feature requests
2. **GitHub Discussions**: For questions and general discussion
3. **Pull Request Reviews**: For code-specific discussions

### Resources

- [Azure AI Foundry Documentation](https://docs.microsoft.com/azure/ai-foundry/)
- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [Streamlit Documentation](https://docs.streamlit.io/)
- [Azure Services Documentation](https://docs.microsoft.com/azure/)

## 🙏 Recognition

Contributors will be recognized in:

- README.md contributors section
- Release notes for significant contributions
- GitHub contributor graphs

Thank you for contributing to the Intelligent Customer Support Agent System! 🎉
