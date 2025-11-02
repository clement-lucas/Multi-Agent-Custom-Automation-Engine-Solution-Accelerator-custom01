# app_kernel.py
import asyncio
import logging
import os
# Azure monitoring
import re
import uuid
from typing import Dict, List, Optional

from common.config.app_config import config
from common.models.messages_kernel import UserLanguage
# FastAPI imports
from fastapi import FastAPI, Query, Request
from fastapi.middleware.cors import CORSMiddleware
# Local imports
from middleware.health_check import HealthCheckMiddleware
from v3.api.router import app_v3
# Semantic Kernel imports
from v3.orchestration.orchestration_manager import OrchestrationManager

# Check if the Application Insights Instrumentation Key is set in the environment variables
connection_string = config.APPLICATIONINSIGHTS_CONNECTION_STRING
if connection_string:
    try:
        # Try to import and configure Application Insights if the module is available
        from azure.monitor.opentelemetry import configure_azure_monitor
        configure_azure_monitor(connection_string=connection_string)
        logging.info(
            "Application Insights configured with the provided Instrumentation Key"
        )
    except ImportError:
        logging.warning(
            "azure-monitor-opentelemetry module not installed. Skipping Application Insights configuration"
        )
else:
    # Log a warning if the Instrumentation Key is not found
    logging.warning(
        "No Application Insights Instrumentation Key found. Skipping configuration"
    )

# Configure logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# Enable detailed logging for semantic kernel and Azure OpenAI
logging.getLogger("semantic_kernel").setLevel(logging.DEBUG)
logging.getLogger("azure.ai.projects").setLevel(logging.DEBUG)
logging.getLogger("azure.core.pipeline.policies.http_logging_policy").setLevel(logging.DEBUG)
logging.getLogger("v3.magentic_agents.proxy_agent").setLevel(logging.DEBUG)

# Suppress INFO logs from 'azure.core.pipeline.policies.http_logging_policy'
# logging.getLogger("azure.core.pipeline.policies.http_logging_policy").setLevel(
#     logging.WARNING
# )
logging.getLogger("azure.identity.aio._internal").setLevel(logging.WARNING)

# # Suppress info logs from OpenTelemetry exporter
logging.getLogger("azure.monitor.opentelemetry.exporter.export._base").setLevel(
    logging.WARNING
)

# Initialize the FastAPI app
app = FastAPI()

frontend_url = config.FRONTEND_SITE_NAME

# Add this near the top of your app.py, after initializing the app
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins for development; restrict in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure health check
app.add_middleware(HealthCheckMiddleware, password="", checks={})
# v3 endpoints
app.include_router(app_v3)
logging.info("Added health check middleware")


@app.get("/config")
async def get_config():
    """
    Return frontend configuration.
    
    This endpoint provides the API URL and authentication settings
    required by the frontend application.
    """
    return {
        "API_URL": "/api",  # Use relative URL for Codespaces compatibility
        "ENABLE_AUTH": False
    }


@app.post("/api/user_browser_language")
async def user_browser_language_endpoint(user_language: UserLanguage, request: Request):
    """
    Receive the user's browser language.

    ---
    tags:
      - User
    parameters:
      - name: language
        in: query
        type: string
        required: true
        description: The user's browser language
    responses:
      200:
        description: Language received successfully
        schema:
          type: object
          properties:
            status:
              type: string
              description: Confirmation message
    """
    config.set_user_local_browser_language(user_language.language)

    # Log the received language for the user
    logging.info(f"Received browser language '{user_language}' for user ")

    return {"status": "Language received successfully"}


# Run the app
if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app_kernel:app", host="127.0.0.1", port=8000, reload=True, log_level="info", access_log=False)
