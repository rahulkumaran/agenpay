"""Tests for payable agent functionality."""

import pytest
from agenpay import Agent, Service
from agenpay.payable import create_app


def test_payable_decorator_registers_service():
    """Test that @agent.payable() registers a service."""
    agent = Agent.create(network="base-sepolia")

    @agent.payable(amount=0.05, description="Test service")
    async def test_func(text: str) -> dict:
        return {"result": text}

    assert "test_func" in agent.services
    service = agent.services["test_func"]
    assert service.price == 0.05
    assert service.description == "Test service"
    assert service.token == "USDC"


def test_payable_decorator_preserves_function():
    """Test that decorator preserves the original function."""
    agent = Agent.create(network="base-sepolia")

    @agent.payable(amount=0.10)
    def my_func(x: int) -> int:
        return x * 2

    # Function should still work normally
    assert my_func(5) == 10


def test_payable_multiple_services():
    """Test registering multiple payable services."""
    agent = Agent.create(network="base-sepolia")

    @agent.payable(amount=0.05)
    async def service_a(text: str) -> dict:
        return {"a": text}

    @agent.payable(amount=0.10, description="Service B")
    async def service_b(data: dict) -> dict:
        return {"b": data}

    @agent.payable(amount=0.02)
    def service_c(value: int) -> int:
        return value

    assert len(agent.services) == 3
    assert "service_a" in agent.services
    assert "service_b" in agent.services
    assert "service_c" in agent.services


def test_payable_unsupported_token():
    """Test that unsupported tokens raise an error."""
    agent = Agent.create(network="base-sepolia")

    with pytest.raises(ValueError, match="Unsupported token"):

        @agent.payable(amount=0.05, token="ETH")
        async def func():
            pass


def test_service_price_units():
    """Test that Service converts price to smallest units correctly."""
    service = Service(
        name="test",
        handler=lambda: None,
        price=0.05,
    )
    # 0.05 USDC = 50000 units (6 decimals)
    assert service.get_price_units() == 50000


def test_service_to_dict():
    """Test Service serialization for service discovery."""
    async def my_handler(text: str) -> dict:
        """Process text."""
        return {"result": text}

    service = Service(
        name="process",
        handler=my_handler,
        price=0.05,
        description="Process some text",
    )

    data = service.to_dict()
    assert data["name"] == "process"
    assert data["endpoint"] == "/process"
    assert data["method"] == "POST"
    assert data["price"] == "0.05 USDC"
    assert data["description"] == "Process some text"


def test_service_request_model_generation():
    """Test that Service generates correct Pydantic model from function signature."""
    async def analyze(text: str, max_length: int = 100, include_metadata: bool = False) -> dict:
        return {}

    service = Service(
        name="analyze",
        handler=analyze,
        price=0.05,
    )

    model = service.get_request_model()

    # Check the model has the expected fields
    assert "text" in model.model_fields
    assert "max_length" in model.model_fields
    assert "include_metadata" in model.model_fields

    # Required field (no default)
    assert model.model_fields["text"].is_required()

    # Optional fields (have defaults)
    assert not model.model_fields["max_length"].is_required()
    assert not model.model_fields["include_metadata"].is_required()


def test_create_app_generates_endpoints():
    """Test that create_app generates correct endpoints."""
    agent = Agent.create(network="base-sepolia")

    @agent.payable(amount=0.05, description="Analyze text")
    async def analyze(text: str) -> dict:
        return {"result": text}

    @agent.payable(amount=0.10)
    async def summarize(text: str, max_length: int = 100) -> dict:
        return {"summary": text[:max_length]}

    app = create_app(agent)

    # Check routes exist
    routes = {route.path for route in app.routes}
    assert "/" in routes
    assert "/health" in routes
    assert "/analyze" in routes
    assert "/summarize" in routes


def test_services_property():
    """Test the services property returns registered services."""
    agent = Agent.create(network="base-sepolia")

    assert agent.services == {}

    @agent.payable(amount=0.05)
    async def test_service():
        pass

    assert len(agent.services) == 1
    assert "test_service" in agent.services


def test_payable_uses_docstring_as_description():
    """Test that @payable uses function docstring when description not provided."""
    agent = Agent.create(network="base-sepolia")

    @agent.payable(amount=0.05)
    async def my_service(text: str) -> dict:
        """This is the docstring description."""
        return {}

    service = agent.services["my_service"]
    assert service.description == "This is the docstring description."


def test_payable_explicit_description_overrides_docstring():
    """Test that explicit description overrides docstring."""
    agent = Agent.create(network="base-sepolia")

    @agent.payable(amount=0.05, description="Explicit description")
    async def my_service(text: str) -> dict:
        """This is the docstring."""
        return {}

    service = agent.services["my_service"]
    assert service.description == "Explicit description"


# Tests for add_service() method

def test_add_service_registers_service():
    """Test that add_service() registers a service."""
    agent = Agent.create(network="base-sepolia")

    async def my_handler(text: str) -> dict:
        return {"result": text}

    agent.add_service("analyze", my_handler, price=0.05, description="Analyze text")

    assert "analyze" in agent.services
    service = agent.services["analyze"]
    assert service.price == 0.05
    assert service.description == "Analyze text"
    assert service.handler is my_handler


def test_add_service_returns_self_for_chaining():
    """Test that add_service() returns self for chaining."""
    agent = Agent.create(network="base-sepolia")

    def fn_a():
        return "a"

    def fn_b():
        return "b"

    result = agent.add_service("a", fn_a, price=0.05).add_service("b", fn_b, price=0.10)

    assert result is agent
    assert len(agent.services) == 2
    assert "a" in agent.services
    assert "b" in agent.services


def test_add_service_unsupported_token():
    """Test that add_service() rejects unsupported tokens."""
    agent = Agent.create(network="base-sepolia")

    with pytest.raises(ValueError, match="Unsupported token"):
        agent.add_service("test", lambda: None, price=0.05, token="ETH")


def test_add_service_simple_lambda():
    """Test that add_service() works with simple lambdas."""
    agent = Agent.create(network="base-sepolia")

    agent.add_service("echo", lambda msg: {"echo": msg}, price=0.01)

    assert "echo" in agent.services
    assert agent.services["echo"].price == 0.01
