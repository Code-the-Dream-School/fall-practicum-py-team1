import logging
import os

logger = logging.getLogger(__name__)


def load_configuration() -> None:
    """
    Load configuration based on the execution environment.

    Local:
        Load configuration from .env.

    AWS Lambda:
        Read configuration from Lambda environment variables
        and retrieve secrets from AWS SSM Parameter Store.
    """

    # Determine the configuration source.
    config_source = os.getenv(
        "APP_CONFIG_SOURCE",
        "aws" if os.getenv("AWS_LAMBDA_FUNCTION_NAME") else "local",
    )

    # LOCAL EXECUTION
    if config_source == "local":
        from dotenv import load_dotenv

        load_dotenv()
        logger.info("Loaded local configuration from .env")
        return

    # AWS LAMBDA EXECUTION
    if config_source != "aws":
        raise ValueError(
            f"Invalid APP_CONFIG_SOURCE: {config_source}. "
            "Expected 'local' or 'aws'."
        )

    logger.info("Loading configuration from AWS")

    # Map application environment variables to the
    # environment variables containing their SSM paths.
    ssm_variables = {
        "SUPABASE_DB_PASSWORD": "SUPABASE_DB_PASSWORD_SSM",
        "SUPABASE_KEY": "SUPABASE_KEY_SSM",
        "OPENWEATHER_API_KEY": "OPENWEATHER_API_KEY_SSM",
    }

    # Validate that all required SSM parameter paths are configured.
    for parameter_variable in ssm_variables.values():
        if not os.getenv(parameter_variable):
            raise ValueError(
                f"Missing required Lambda environment variable: "
                f"{parameter_variable}"
            )

    import boto3

    ssm = boto3.client(
        "ssm",
        region_name=os.getenv("AWS_REGION", "us-east-2"),
    )

    for target_variable, parameter_variable in ssm_variables.items():

        # Get the SSM parameter path from Lambda environment.
        parameter_name = os.environ[parameter_variable]

        # Retrieve the secret from SSM.
        response = ssm.get_parameter(
            Name=parameter_name,
            WithDecryption=True,
        )

        # Make the secret available to existing pipeline code.
        os.environ[target_variable] = response["Parameter"]["Value"]

        logger.info(
            "Successfully loaded %s from SSM",
            target_variable,
        )

    logger.info("AWS configuration loading completed")
