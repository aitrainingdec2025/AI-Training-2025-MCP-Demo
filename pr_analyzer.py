# import sys
# import os
# import traceback
# import logging
# from typing import Any, List, Dict

# from mcp.server.fastmcp import FastMCP
# from github_integration import fetch_pr_changes
# from notion_client import Client
# from notion_client.errors import APIResponseError, RequestTimeoutError
# from dotenv import load_dotenv

# # ----------------------------------------------------------------------
# # Logging setup
# # ----------------------------------------------------------------------
# # Logs go to stderr so they don't interfere with MCP stdio protocol.
# logging.basicConfig(
#     level=logging.DEBUG,
#     stream=sys.stderr,
#     format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
# )
# logger = logging.getLogger("PRAnalyzer")


# class PRAnalyzer:
#     def __init__(self):
#         # Load environment variables
#         load_dotenv()
#         logger.debug("Environment variables loaded from .env (if present).")

#         # Initialize MCP Server
#         self.mcp = FastMCP("github_pr_analysis")
#         logger.info("MCP Server initialized.")

#         # Initialize Notion client
#         self._init_notion()

#         # Register MCP tools
#         self._register_tools()

#     def _init_notion(self):
#         """Initialize the Notion client with API key and page ID."""
#         try:
#             self.notion_api_key = os.getenv("NOTION_API_KEY")
#             self.notion_page_id = os.getenv("NOTION_PAGE_ID")

#             if not self.notion_api_key:
#                 logger.error("NOTION_API_KEY is missing in environment variables.")
#                 raise ValueError("Missing NOTION_API_KEY in environment variables")

#             if not self.notion_page_id:
#                 logger.error("NOTION_PAGE_ID is missing in environment variables.")
#                 raise ValueError("Missing NOTION_PAGE_ID in environment variables")

#             # NEVER log full secrets
#             masked_key = self.notion_api_key[:4] + "..." if self.notion_api_key else "None"
#             logger.debug(f"Using NOTION_API_KEY starting with: {masked_key}")
#             logger.debug(f"Using NOTION_PAGE_ID: {self.notion_page_id}")

#             self.notion = Client(auth=self.notion_api_key)

#             # Try to log Notion version if available
#             notion_version = getattr(self.notion, "notion_version", None)
#             logger.info(
#                 "Notion client initialized successfully. "
#                 f"Notion-Version: {notion_version if notion_version else 'default/unknown'}"
#             )

#         except Exception as e:
#             logger.exception("Error initializing Notion client: %s", e)
#             sys.exit(1)

#     def _register_tools(self):
#         """Register MCP tools for PR analysis."""

#         @self.mcp.tool()
#         async def fetch_pr(repo_owner: str, repo_name: str, pr_number: int) -> Dict[str, Any]:
#             """Fetch changes from a GitHub pull request."""
#             logger.info("Fetching PR #%s from %s/%s", pr_number, repo_owner, repo_name)
#             try:
#                 pr_info = fetch_pr_changes(repo_owner, repo_name, pr_number)
#                 if pr_info is None:
#                     logger.warning("fetch_pr_changes returned None for PR #%s", pr_number)
#                     return {}
#                 logger.debug("PR information fetched successfully: %s", pr_info)
#                 return pr_info
#             except Exception as e:
#                 logger.exception("Error fetching PR: %s", e)
#                 return {}

#         @self.mcp.tool()
#         async def create_notion_page(title: str, content: str) -> str:
#             """
#             Create a Notion page with PR analysis.
#             Adds detailed logging for debugging failures.
#             """
#             logger.info("create_notion_page called with title=%r (len(content)=%d)", title, len(content))

#             # Build payload separately so we can log it
#             parent_payload = {
#                 "type": "page_id",
#                 "page_id": self.notion_page_id,
#             }
#             properties_payload = {
#                 "title": {
#                     "title": [
#                         {
#                             "text": {
#                                 "content": title
#                             }
#                         }
#                     ]
#                 }
#             }
#             children_payload = [
#                 {
#                     "object": "block",
#                     "type": "paragraph",
#                     "paragraph": {
#                         "rich_text": [
#                             {
#                                 "type": "text",
#                                 "text": {"content": content}
#                             }
#                         ]
#                     }
#                 }
#             ]

#             logger.debug("Notion pages.create payload parent=%s", parent_payload)
#             logger.debug("Notion pages.create payload properties=%s", properties_payload)
#             logger.debug("Notion pages.create payload children=%s", children_payload)

#             try:
#                 response = self.notion.pages.create(
#                     parent=parent_payload,
#                     properties=properties_payload,
#                     children=children_payload,
#                 )

#                 logger.info("Notion page '%s' created successfully.", title)
#                 logger.debug("Notion pages.create response: %s", response)
#                 return f"Notion page '{title}' created successfully!"

#             except APIResponseError as e:
#                 # Notion-specific API errors give useful info
#                 logger.error(
#                     "Notion APIResponseError while creating page. "
#                     "code=%s, status=%s, message=%s",
#                     getattr(e, "code", None),
#                     getattr(e, "status", None),
#                     str(e),
#                 )
#                 logger.debug("Full APIResponseError traceback:\n%s", traceback.format_exc())
#                 return f"Error creating Notion page (APIResponseError): {e}"

#             except RequestTimeoutError as e:
#                 logger.error("Notion RequestTimeoutError while creating page: %s", e)
#                 logger.debug("Full RequestTimeoutError traceback:\n%s", traceback.format_exc())
#                 return f"Error creating Notion page (RequestTimeoutError): {e}"

#             except Exception as e:
#                 # Catch-all for anything else
#                 logger.error("Unexpected error creating Notion page: %s", e)
#                 logger.debug("Full unexpected error traceback:\n%s", traceback.format_exc())
#                 return f"Error creating Notion page (Unexpected): {e}"

#     def run(self):
#         """Start the MCP server."""
#         try:
#             logger.info("Running MCP Server for GitHub PR Analysis...")
#             self.mcp.run(transport="stdio")
#         except Exception as e:
#             logger.exception("Fatal Error in MCP Server: %s", e)
#             sys.exit(1)


# if __name__ == "__main__":
#     analyzer = PRAnalyzer()
#     analyzer.run()
"""MCP server for analyzing GitHub PRs and posting summaries to Notion."""

from __future__ import annotations

import logging
import os
import sys
import traceback
from typing import Any, Dict

from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP
from notion_client import Client
from notion_client.errors import APIResponseError, RequestTimeoutError

from github_integration import fetch_pr_changes

# ----------------------------------------------------------------------
# Logging setup
# ----------------------------------------------------------------------
logging.basicConfig(
    # Use DEBUG only if LOG_LEVEL=DEBUG is set in the environment
    level=logging.DEBUG if os.getenv("LOG_LEVEL", "").upper() == "DEBUG" else logging.INFO,
    stream=sys.stderr,  # do not interfere with MCP stdio protocol
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("PRAnalyzer")

NOTION_API_KEY_ENV = "NOTION_API_KEY"
NOTION_PAGE_ID_ENV = "NOTION_PAGE_ID"


class PRAnalyzer:
    """Encapsulates MCP tools for GitHub PR analysis and Notion integration."""

    def __init__(self) -> None:
        # Load environment variables
        load_dotenv()
        logger.debug("Environment variables loaded from .env (if present).")

        # Initialize MCP Server
        self.mcp = FastMCP("github_pr_analysis")
        logger.info("MCP Server initialized.")

        # Initialize Notion client
        self.notion: Client
        self.notion_api_key: str
        self.notion_page_id: str
        self._init_notion()

        # Register MCP tools
        self._register_tools()

    def _init_notion(self) -> None:
        """Initialize the Notion client with API key and page ID."""
        try:
            self.notion_api_key = os.getenv(NOTION_API_KEY_ENV, "")
            self.notion_page_id = os.getenv(NOTION_PAGE_ID_ENV, "")

            missing_vars = [
                name
                for name, value in [
                    (NOTION_API_KEY_ENV, self.notion_api_key),
                    (NOTION_PAGE_ID_ENV, self.notion_page_id),
                ]
                if not value
            ]
            if missing_vars:
                pretty = ", ".join(missing_vars)
                logger.error("Missing required environment variable(s): %s", pretty)
                raise RuntimeError(f"Missing required environment variable(s): {pretty}")

            # NEVER log full secrets
            masked_key = f"{self.notion_api_key[:4]}..."
            logger.debug("Using %s starting with: %s", NOTION_API_KEY_ENV, masked_key)
            logger.debug("Using %s: %s", NOTION_PAGE_ID_ENV, self.notion_page_id)

            self.notion = Client(auth=self.notion_api_key)

            notion_version = getattr(self.notion, "notion_version", None)
            logger.info(
                "Notion client initialized successfully. Notion-Version: %s",
                notion_version if notion_version else "default/unknown",
            )

        except Exception as exc:
            logger.exception("Error initializing Notion client: %s", exc)
            # Fail fast: without Notion there is no point in running this MCP
            sys.exit(1)

    def _register_tools(self) -> None:
        """Register MCP tools for PR analysis."""

        @self.mcp.tool()
        async def fetch_pr(repo_owner: str, repo_name: str, pr_number: int) -> Dict[str, Any]:
            """Fetch changes from a GitHub pull request.

            Args:
                repo_owner: GitHub organization or username.
                repo_name: Name of the repository.
                pr_number: Pull request number.

            Returns:
                A dictionary with PR metadata and file changes, or an empty dict on error.
            """
            logger.info("Fetching PR #%s from %s/%s", pr_number, repo_owner, repo_name)
            try:
                pr_info = fetch_pr_changes(repo_owner, repo_name, pr_number)
                if pr_info is None:
                    logger.warning("fetch_pr_changes returned None for PR #%s", pr_number)
                    return {}
                logger.debug("PR information fetched successfully.")
                return pr_info
            except Exception as exc:
                logger.exception("Error fetching PR #%s: %s", pr_number, exc)
                return {}

        @self.mcp.tool()
        async def create_notion_page(title: str, content: str) -> str:
            """Create a Notion page with PR analysis content.

            The new page is created as a child of the configured NOTION_PAGE_ID.
            """
            if not title.strip():
                logger.warning("create_notion_page called with an empty title.")
                return "Error: title cannot be empty."

            if not content.strip():
                logger.warning("create_notion_page called with empty content.")
                return "Error: content cannot be empty."

            logger.info(
                "create_notion_page called with title=%r (content_length=%d)",
                title,
                len(content),
            )

            parent_payload = {"type": "page_id", "page_id": self.notion_page_id}
            properties_payload = {
                "title": {
                    "title": [
                        {
                            "text": {
                                "content": title,
                            }
                        }
                    ]
                }
            }
            children_payload = [
                {
                    "object": "block",
                    "type": "paragraph",
                    "paragraph": {
                        "rich_text": [
                            {
                                "type": "text",
                                "text": {"content": content},
                            }
                        ]
                    },
                }
            ]

            logger.debug("Notion pages.create parent=%s", parent_payload)
            logger.debug("Notion pages.create properties=%s", properties_payload)
            logger.debug("Notion pages.create children=%s", children_payload)

            try:
                response = self.notion.pages.create(
                    parent=parent_payload,
                    properties=properties_payload,
                    children=children_payload,
                )

                logger.info("Notion page %r created successfully.", title)
                logger.debug("Notion pages.create response: %s", response)
                return f"Notion page '{title}' created successfully!"

            except APIResponseError as api_err:
                logger.error(
                    "Notion APIResponseError while creating page. code=%s, status=%s, message=%s",
                    getattr(api_err, "code", None),
                    getattr(api_err, "status", None),
                    str(api_err),
                )
                logger.debug(
                    "Full APIResponseError traceback:\n%s",
                    traceback.format_exc(),
                )
                return f"Error creating Notion page (APIResponseError): {api_err}"

            except RequestTimeoutError as timeout_err:
                logger.error("Notion RequestTimeoutError while creating page: %s", timeout_err)
                logger.debug(
                    "Full RequestTimeoutError traceback:\n%s",
                    traceback.format_exc(),
                )
                return f"Error creating Notion page (RequestTimeoutError): {timeout_err}"

            except Exception as exc:
                logger.error("Unexpected error creating Notion page: %s", exc)
                logger.debug(
                    "Full unexpected error traceback:\n%s",
                    traceback.format_exc(),
                )
                return f"Error creating Notion page (Unexpected): {exc}"

    def run(self) -> None:
        """Start the MCP server."""
        try:
            logger.info("Running MCP Server for GitHub PR Analysis...")
            self.mcp.run(transport="stdio")
        except Exception as exc:
            logger.exception("Fatal error in MCP Server: %s", exc)
            sys.exit(1)


def main() -> None:
    analyzer = PRAnalyzer()
    analyzer.run()


if __name__ == "__main__":
    main()
