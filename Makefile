# NDIS MCP Server Makefile

.PHONY: install install-dev test lint format type-check clean build run help

# Default target
help:
	@echo "NDIS MCP Server - Available Commands:"
	@echo ""
	@echo "  install      Install package and dependencies"
	@echo "  install-dev  Install package with development dependencies"
	@echo "  test         Run test suite"
	@echo "  lint         Run code linting"
	@echo "  format       Format code with black and isort"
	@echo "  type-check   Run type checking with mypy"
	@echo "  clean        Clean build artifacts"
	@echo "  build        Build package"
	@echo "  run          Run the MCP server"
	@echo "  help         Show this help message"

# Installation
install:
	pip install -e .

install-dev:
	pip install -e .[dev]

# Testing
test:
	pytest tests/ -v

test-coverage:
	pytest tests/ --cov=ndis_mcp_server --cov-report=html --cov-report=term

# Code quality
lint:
	ruff check src/ tests/

lint-fix:
	ruff check --fix src/ tests/

format:
	black src/ tests/
	isort src/ tests/

type-check:
	mypy src/

# Build and clean
clean:
	rm -rf build/
	rm -rf dist/
	rm -rf *.egg-info/
	rm -rf .pytest_cache/
	rm -rf .coverage
	rm -rf htmlcov/
	find . -type d -name __pycache__ -delete
	find . -type f -name "*.pyc" -delete

build: clean
	python -m build

# Development
run:
	python -m ndis_mcp_server.server

debug:
	DEBUG_MODE=true LOG_LEVEL=DEBUG python -m ndis_mcp_server.server

# Health check
health-check:
	python -c "import asyncio; from ndis_mcp_server.database import db_manager; print(asyncio.run(db_manager.health_check()))"

# Quality check (run all checks)
check: lint type-check test
	@echo "All quality checks passed!"

# Setup development environment
setup-dev: install-dev
	@echo "Development environment setup complete!"
	@echo "Don't forget to:"
	@echo "1. Copy .env.example to .env and configure your database"
	@echo "2. Set up your Claude Desktop configuration"