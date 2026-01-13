# Tests (tests/)

This directory contains unit tests and integration tests for the project.

## Purpose
Ensure code quality and correctness through automated testing.

## Structure
Mirror the structure of `src/` directory:
```
tests/
├── __init__.py
├── test_network_analysis.py
├── test_fairness_metrics.py
└── test_visualization.py
```

## Running Tests
```bash
# Run all tests
pytest tests/

# Run specific test file
pytest tests/test_network_analysis.py

# Run with coverage
pytest --cov=src tests/
```

## Best Practices
- Write tests for all core functionality
- Use pytest as the testing framework
- Aim for high code coverage
- Include both unit tests and integration tests
