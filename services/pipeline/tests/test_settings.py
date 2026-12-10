import os
from unittest.mock import MagicMock, call, patch

import pytest

from core.settings import load_configuration


def clear_configuration_env(monkeypatch):
    """Remove configuration variables before each test."""
    variables = [
        "APP_CONFIG_SOURCE",
        "AWS_LAMBDA_FUNCTION_NAME",
        "AWS_REGION",
        "SUPABASE_DB_PASSWORD",
        "SUPABASE_KEY",
        "OPENWEATHER_API_KEY",
        "SUPABASE_DB_PASSWORD_SSM",
        "SUPABASE_KEY_SSM",
        "OPENWEATHER_API_KEY_SSM",
    ]

    for variable in variables:
        monkeypatch.delenv(variable, raising=False)


def configure_aws_environment(monkeypatch):
    """Set the required AWS SSM parameter paths."""
    monkeypatch.setenv("APP_CONFIG_SOURCE", "aws")
    monkeypatch.setenv(
        "SUPABASE_DB_PASSWORD_SSM",
        "/city-air-tracker/ingest/SUPABASE_DB_PASSWORD",
    )
    monkeypatch.setenv(
        "SUPABASE_KEY_SSM",
        "/city-air-tracker/ingest/SUPABASE_KEY",
    )
    monkeypatch.setenv(
        "OPENWEATHER_API_KEY_SSM",
        "/city-air-tracker/ingest/OPENWEATHER_API_KEY",
    )


def test_local_configuration_loads_dotenv(monkeypatch):
    clear_configuration_env(monkeypatch)
    monkeypatch.setenv("APP_CONFIG_SOURCE", "local")

    with patch("dotenv.load_dotenv") as mock_load_dotenv:
        load_configuration()

    mock_load_dotenv.assert_called_once()


def test_defaults_to_local_outside_lambda(monkeypatch):
    clear_configuration_env(monkeypatch)

    with patch("dotenv.load_dotenv") as mock_load_dotenv:
        load_configuration()

    mock_load_dotenv.assert_called_once()


def test_aws_configuration_retrieves_ssm_parameters(monkeypatch):
    clear_configuration_env(monkeypatch)
    configure_aws_environment(monkeypatch)

    mock_ssm = MagicMock()

    mock_ssm.get_parameter.side_effect = [
        {"Parameter": {"Value": "db-password"}},
        {"Parameter": {"Value": "supabase-key"}},
        {"Parameter": {"Value": "weather-api-key"}},
    ]

    with patch("boto3.client", return_value=mock_ssm) as mock_client:
        load_configuration()

    mock_client.assert_called_once_with(
        "ssm",
        region_name="us-east-2",
    )

    assert os.environ["SUPABASE_DB_PASSWORD"] == "db-password"
    assert os.environ["SUPABASE_KEY"] == "supabase-key"
    assert os.environ["OPENWEATHER_API_KEY"] == "weather-api-key"

    assert mock_ssm.get_parameter.call_count == 3

    for parameter_call in mock_ssm.get_parameter.call_args_list:
        assert parameter_call.kwargs["WithDecryption"] is True


def test_aws_configuration_uses_lambda_environment(monkeypatch):
    clear_configuration_env(monkeypatch)

    monkeypatch.setenv("AWS_LAMBDA_FUNCTION_NAME", "test-lambda")
    configure_aws_environment(monkeypatch)

    mock_ssm = MagicMock()
    mock_ssm.get_parameter.return_value = {
        "Parameter": {"Value": "test-secret"}
    }

    with patch("boto3.client", return_value=mock_ssm):
        load_configuration()

    assert mock_ssm.get_parameter.call_count == 3


def test_aws_configuration_uses_custom_region(monkeypatch):
    clear_configuration_env(monkeypatch)
    configure_aws_environment(monkeypatch)
    monkeypatch.setenv("AWS_REGION", "us-west-2")

    with patch("boto3.client") as mock_client:
        mock_ssm = MagicMock()
        mock_ssm.get_parameter.return_value = {
            "Parameter": {"Value": "test-secret"}
        }
        mock_client.return_value = mock_ssm

        load_configuration()

    mock_client.assert_called_once_with(
        "ssm",
        region_name="us-west-2",
    )


def test_missing_ssm_environment_variable(monkeypatch):
    clear_configuration_env(monkeypatch)
    configure_aws_environment(monkeypatch)

    monkeypatch.delenv("SUPABASE_KEY_SSM")

    with pytest.raises(
        ValueError,
        match="SUPABASE_KEY_SSM",
    ):
        load_configuration()


def test_invalid_configuration_source(monkeypatch):
    clear_configuration_env(monkeypatch)
    monkeypatch.setenv("APP_CONFIG_SOURCE", "invalid")

    with pytest.raises(ValueError, match="Invalid APP_CONFIG_SOURCE"):
        load_configuration()


def test_missing_ssm_parameter_propagates_error(monkeypatch):
    clear_configuration_env(monkeypatch)
    configure_aws_environment(monkeypatch)

    mock_ssm = MagicMock()
    mock_ssm.get_parameter.side_effect = RuntimeError(
        "ParameterNotFound"
    )

    with patch("boto3.client", return_value=mock_ssm):
        with pytest.raises(RuntimeError, match="ParameterNotFound"):
            load_configuration()
