# Gmail MCP Server

A remote **Gmail Model Context Protocol (MCP) Server** that enables AI assistants, autonomous agents, and applications to interact with Gmail through structured tools.

Built using Python 3.13, FastMCP, Gmail API, and Google OAuth 2.0, the server provides email search, message retrieval, conversation retrieval, and attachment downloads.

The server supports local execution through STDIO and remote access through Streamable HTTP.

For remote deployments, it uses Google OAuth 2.0 for user authorization, Supabase PostgreSQL for persistent OAuth storage, and encrypted token storage to support multiple users without sharing Google credentials.

Connect it to OpenAI Codex, Claude Desktop, or your own MCP-compatible AI agent.

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Architecture](#architecture)
- [Available MCP Tools](#available-mcp-tools)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [Google Cloud Configuration](#google-cloud-configuration)
- [Authentication and OAuth](#authentication-and-oauth)
- [Configuration and Environment Variables](#configuration-and-environment-variables)
- [Integration Guide](#integration-guide)
  - [1. Clone and Run Your Own Instance](#1-clone-and-run-your-own-instance)
  - [2. Codex Desktop Integration](#2-codex-desktop-integration)
  - [3. Claude Desktop Integration](#3-claude-desktop-integration)
  - [4. Custom AI Agent Integration](#4-custom-ai-agent-integration)
- [Remote Deployment](#remote-deployment)
- [Local STDIO vs Remote HTTP](#local-stdio-vs-remote-http)
- [Read-Only Operations](#read-only-operations)
- [Usage Examples](#usage-examples)
- [Testing](#testing)
- [Continuous Integration](#continuous-integration)
- [Error Handling](#error-handling)
- [Security](#security)
- [Troubleshooting](#troubleshooting)
- [Contributing](#contributing)
- [License](#license)

---

## Overview

Managing emails through natural-language interfaces requires reliable message retrieval, flexible search, conversation context, and secure access to personal mailbox data.

This MCP server provides a structured interface between AI assistants and Gmail.

Instead of implementing Gmail API operations separately in every AI application, developers can connect to this MCP server and reuse its tools.

### Supported Operations

- Search emails by sender, recipient, subject, and keywords.
- Filter emails by date and time ranges.
- Find emails with or without attachments.
- Filter messages by read status.
- Retrieve complete email details.
- Retrieve messages belonging to a Gmail conversation.
- Download email attachments.
- Access the authenticated user's Gmail account through OAuth.
- Retrieve structured email metadata and content.

### Design Principles

- **Reusable:** One MCP server can be integrated into multiple MCP-compatible applications.
- **Multi-user OAuth:** Remote users authorize their own Google accounts.
- **Secure Token Storage:** OAuth credentials are encrypted before persistent storage.
- **Read-Only Access:** Uses Gmail's read-only permission scope.
- **Stateless Request Processing:** User authorization and request-specific execution are handled separately.
- **Modular Architecture:** Authentication, storage, services, validation, and MCP tools are separated.
- **Bounded Retrieval:** Email bodies, conversations, and attachments have configurable limits.
- **Validated Operations:** Tool arguments are validated before Gmail API operations.

## Features

### 1. Email Search

Search Gmail messages using multiple optional filters:

- Sender.
- Recipient.
- Subject.
- Keywords and phrases.
- Start and end dates.
- Specific date and time ranges.
- Attachment presence.
- Read and unread status.
- Pagination.

Multiple supplied filters can be combined in a single search.

### 2. Email Details

Retrieve a specific email using its Gmail message ID.

The response includes:

- Sender and recipient information.
- Subject and timestamps.
- Email body.
- Message and conversation IDs.
- Labels.
- Attachment metadata.
- Body truncation information.

Email body retrieval is bounded by configurable byte limits.

### 3. Conversation Retrieval

Retrieve messages belonging to a Gmail conversation using its thread ID.

Supported information includes:

- Conversation ID.
- Message IDs.
- Sender and recipient.
- Subject.
- Timestamps.
- Message bodies.
- Attachment metadata.
- Conversation truncation information.

The tool retrieves a bounded number of the latest messages while preserving conversation order.

### 4. Attachment Downloads

Retrieve and save attachments from Gmail messages.

The attachment service provides:

- Base64URL decoding.
- Filename sanitization.
- MIME type detection.
- Attachment size validation.
- Unique filename generation.
- Protection against accidental file overwrites.

The default maximum attachment size is 25 MB.

### 5. Google OAuth Authentication

- Google OAuth 2.0 integration.
- User authorization for remote access.
- Gmail read-only permission scope.
- Token refresh support through Google authentication.
- Persistent OAuth storage.
- Encrypted OAuth token persistence.
- User-specific authorization records.

### 6. Reliability and Validation

- Pydantic input schemas.
- Date and time validation.
- Message and thread ID validation.
- Configurable response limits.
- Bounded concurrent Gmail API requests.
- Centralized error handling.
- Structured tool responses.
- Automated unit, integration, and contract testing.
- GitHub Actions CI.

## Architecture

The project separates MCP tool execution, Gmail business logic, Google authentication, and persistent OAuth storage.

### High-Level Architecture

```text
                 MCP CLIENT / AI AGENT
                           |
                           |
                      MCP Requests
                           |
                           v
                   +----------------+
                   |    FastMCP     |
                   |     Server     |
                   |   server.py    |
                   +----------------+
                           |
                           v
                     MCP Tool Layer
                           |
             +-------------+-------------+
             |             |             |
             v             v             v
         Search Tools   Email Tools   Attachment Tool
             |             |             |
             +-------------+-------------+
                           |
                           v
                     Service Layer
                           |
              +------------+------------+
              |            |            |
              v            v            v
          Gmail API    Email Parser  Attachment
          Service                     Service
              |            |            |
              +------------+------------+
                           |
                           v
                        Gmail API
                           |
                           v
                       Gmail Account


                 AUTHENTICATION LAYER
                 --------------------

                   Google OAuth 2.0
                           |
                           v
                    OAuth Provider
                           |
                           v
                 User Authorization
                           |
                           v
                  Token Management
                           |
                           v
                    Token Storage
                           |
                           v
                  Supabase PostgreSQL
                           |
                           v
                  Encrypted OAuth Tokens
```

### Request Processing

1. The AI assistant receives a user's email-related request.
2. The MCP client selects an appropriate tool and supplies its arguments.
3. FastMCP exposes the registered tool and input schema.
4. Pydantic validates and normalizes the arguments.
5. The server identifies the authenticated Google account.
6. The service layer communicates with the Gmail API.
7. Email content is parsed or attachments are retrieved as required.
8. The server applies response and file-size limits.
9. A structured result is returned to the MCP client.

### Remote OAuth Flow

```text
       MCP CLIENT
            |
            | Connect to remote MCP
            v
      FASTMCP SERVER
            |
            | Authentication required
            v
      GOOGLE OAUTH FLOW
            |
            v
      GOOGLE AUTHORIZATION
            |
            | User approves access
            v
      GOOGLE CALLBACK
            |
            v
      TOKEN MANAGEMENT
            |
            v
      TOKEN ENCRYPTION
            |
            v
      SUPABASE STORAGE
            |
            v
      AUTHENTICATED MCP SESSION
            |
            v
      GMAIL TOOL OPERATIONS
```

The OAuth authorization flow and Gmail service layer are separated.

The OAuth provider handles authentication, while the storage layer persists encrypted OAuth information for authorized users.

## Available MCP Tools

The server exposes four primary Gmail tools.

| No. | Tool | Description |
|---|---|---|
| 1 | `search_emails` | Search Gmail messages using sender, recipient, subject, keyword, date, time, attachment, and read-status filters |
| 2 | `get_email_details` | Retrieve the content and metadata of a specific email using its message ID |
| 3 | `get_email_conversation` | Retrieve messages belonging to a Gmail conversation using its thread ID |
| 4 | `get_attachment` | Download an email attachment and save it locally |

### 1. `search_emails`

Search Gmail messages using optional filters.

**Supported parameters:**

| Parameter | Type | Description |
|---|---|---|
| `sender` | `str \| None` | Filter by sender name or email address |
| `recipient` | `str \| None` | Filter by recipient |
| `subject` | `str \| None` | Search by subject phrase |
| `keyword` | `str \| None` | Search by keyword or phrase |
| `start_date` | `str \| None` | Inclusive starting date |
| `end_date` | `str \| None` | Inclusive ending date |
| `time_date` | `str \| None` | Date for a time-based search |
| `start_time` | `str \| None` | Starting time |
| `end_time` | `str \| None` | Ending time |
| `has_attachment` | `bool \| None` | Filter by attachment presence |
| `is_unread` | `bool \| None` | Filter by read status |
| `max_results` | `int` | Maximum number of results, from 1 to 50; default 10 |
| `page_token` | `str \| None` | Token for continuing a previous search |

**Date and time formats:**

- Dates: `YYYY-MM-DD`
- Times: `HH:MM` using the 24-hour format.

**Search behavior:**

- Multiple supplied filters are combined.
- When no filters are supplied, the tool returns the most recent emails.
- Time-based searches require `time_date`, `start_time`, and `end_time`.
- Time ranges crossing midnight are supported.
- Pagination uses the `next_page_token` returned from a previous search.
- The configured user timezone is applied to time-based searches.

**Response includes:**

- Email message IDs.
- Conversation/thread IDs.
- Sender and recipient.
- Subject and timestamps.
- Gmail conversation URL.
- Snippet.
- Attachment metadata where checked.
- Labels.
- Result count and estimated matching count.
- Next pagination token.
- Timezone and content warning.

The search tool returns email metadata rather than complete email bodies. Use `get_email_details` or `get_email_conversation` to retrieve content.

### 2. `get_email_details`

Retrieve a specific email using its Gmail message ID.

**Supported parameters:**

| Parameter | Type | Description |
|---|---|---|
| `message_id` | `str` | Gmail message ID returned by `search_emails` |
| `max_body_bytes` | `int` | Maximum email body size in bytes; defaults to 32 KB |

Returns:

- Message ID.
- Conversation/thread ID.
- Sender and recipient.
- Subject and timestamps.
- Parsed email body.
- Labels.
- Attachment metadata.
- Body size and truncation status.
- Gmail conversation URL.

This tool does not download attachments or modify the mailbox.

### 3. `get_email_conversation`

Retrieve messages belonging to a Gmail conversation using its thread ID.

**Supported parameters:**

| Parameter | Type | Description |
|---|---|---|
| `thread_id` | `str` | Gmail conversation/thread ID |
| `max_messages` | `int` | Maximum number of latest messages; defaults to 20 and accepts values from 1 to 20 |

Returns:

- Conversation/thread ID.
- Gmail conversation URL.
- Message count.
- Returned message count.
- Individual message headers.
- Message bodies.
- Attachment metadata.
- Truncation indicators.

Conversation bodies are subject to aggregate size limits.

### 4. `get_attachment`

Download an attachment using the message and attachment identifiers.

**Supported parameters:**

| Parameter | Type | Description |
|---|---|---|
| `message_id` | `str` | Gmail message ID |
| `attachment_id` | `str` | Attachment identifier from email metadata |
| Additional attachment metadata | Object | Filename, MIME type, and size information required by the tool |

The attachment is saved in the configured download directory.

**Attachment safeguards:**

- Maximum default size of 25 MB.
- Filename sanitization.
- Base64URL decoding validation.
- MIME type detection.
- Unique filename generation.
- No accidental overwriting of an existing file.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.13+ | Core implementation |
| FastMCP | MCP server and transport |
| Model Context Protocol | Communication with AI clients |
| Gmail API | Email search, retrieval, and attachment access |
| Google OAuth 2.0 | User authorization |
| Supabase PostgreSQL | Persistent OAuth storage |
| Fernet encryption | OAuth token encryption |
| Pydantic | Input validation and schema constraints |
| `uv` | Dependency management |
| Pytest | Automated testing |
| pytest-cov | Test coverage reporting |
| GitHub Actions | Continuous integration |
| FastMCP Cloud | Remote application deployment |

## Project Structure

```text
email-mcp-remote/
│
├── .github/
│   └── workflows/
│       └── ci.yml
│
├── auth/
│   ├── google_auth.py
│   └── oauth_provider.py
│
├── config/
│
├── errors/
│   ├── error_handler.py
│   └── exceptions.py
│
├── services/
│   ├── attachment_service.py
│   ├── email_parser.py
│   ├── gmail_service.py
│   ├── search.py
│   └── get_services.py
│
├── storage/
│   └── oauth_storage.py
│
├── validator/
│   └── pydantic_class.py
│
├── utils/
│   ├── constraint_window.py
│   └── user_timezone.py
│
├── tests/
│   ├── unit/
│   ├── integration/
│   └── contracts/
│
├── downloads/
│
├── .env.example
├── .gitignore
├── .python-version
├── pyproject.toml
├── server.py
├── uv.lock
└── README.md
```

The structure above describes the main application components. Refer to the repository for the complete and current test and utility file listing.

## Getting Started

### Prerequisites

- Python 3.13 or newer.
- Git.
- [uv](https://docs.astral.sh/uv/).
- Google account with Gmail.
- Google Cloud project.
- Gmail API enabled.
- Google OAuth credentials.
- Supabase project with PostgreSQL database for remote OAuth storage.

### Install uv

**Windows:**

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

**macOS / Linux:**

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Verify:

```bash
uv --version
```

### 1. Clone the Repository

```bash
git clone https://github.com/satyamnewale/email-mcp-remote.git

cd email-mcp-remote
```

### 2. Create a Virtual Environment

```bash
uv venv
```

Activate on Windows:

```powershell
.venv\Scripts\Activate.ps1
```

Activate on macOS / Linux:

```bash
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
uv sync
```

## Google Cloud Configuration

A Google Cloud project is required to access the Gmail API and authorize users.

### Step 1: Create a Google Cloud Project

1. Open [Google Cloud Console](https://console.cloud.google.com/).
2. Create a new project or select an existing project.
3. Open **APIs & Services**.
4. Navigate to **Library**.
5. Search for **Gmail API**.
6. Enable the API.

Official documentation:

https://developers.google.com/workspace/gmail/api

### Step 2: Configure Google Auth Platform

1. Open [Google Auth Platform](https://console.cloud.google.com/auth).
2. Configure the application name.
3. Provide the required support email.
4. Configure the application audience.
5. Configure developer contact information.
6. Review and configure the OAuth consent screen.

If the application is in Testing mode, add the Google accounts that need authorization as test users.

### Step 3: Configure OAuth Scopes

The server uses the Gmail read-only scope:

```text
https://www.googleapis.com/auth/gmail.readonly
```

This scope permits reading Gmail messages and their attachments.

It does not provide permission to send, delete, or modify email messages.

Google OAuth documentation:

https://developers.google.com/identity/protocols/oauth2

## Authentication and OAuth

The remote server uses Google OAuth 2.0 for user authorization.

Unlike a local application that stores a user's token in a local file, the remote deployment requires centralized persistent storage for multiple users.

### Authentication Flow

1. The MCP client connects to the remote server.
2. FastMCP identifies that authentication is required.
3. The user is redirected through Google OAuth authorization.
4. Google returns the authorization response to the configured callback.
5. The OAuth provider processes the authorization.
6. OAuth credentials are encrypted.
7. Encrypted authorization data is persisted in Supabase PostgreSQL.
8. The authenticated client can invoke Gmail tools.

### OAuth Storage

The remote implementation uses:

- Supabase PostgreSQL.
- FastMCP PostgreSQL key-value storage.
- Fernet encryption.
- Persistent user-specific OAuth records.

The database stores encrypted OAuth information rather than relying on a local `token.json` file.

### Multi-User Authentication

Each user authorizes their own Google account.

The server uses the authenticated user's authorization context when making Gmail API requests.

Users do not share a single Gmail access token.

## Configuration and Environment Variables

The remote deployment requires environment variables for the public server URL, Google OAuth credentials, and persistent OAuth storage.

Configure the following variables in the deployment environment.

| Variable | Purpose |
|---|---|
| `MCP_BASE_URL` | Public base URL of the deployed MCP server |
| `GOOGLE_CLIENT_ID` | Google OAuth client ID |
| `GOOGLE_CLIENT_SECRET` | Google OAuth client secret |
| `FASTMCP_JWT_SIGNING_KEY` | Signing key used by FastMCP |
| `SUPABASE_DB_URL` | PostgreSQL connection URL |
| `OAUTH_ENCRYPTION_KEY` | Fernet key used to encrypt OAuth storage |

**Important configuration notes:**

- `MCP_BASE_URL` must contain the public base URL without `/mcp` or `/auth/callback`.
- `SUPABASE_DB_URL` must be a valid PostgreSQL connection URL.
- `OAUTH_ENCRYPTION_KEY` must be a valid Fernet-compatible key.
- Keep all secrets outside version control.
- Use the same configured values consistently across the deployed application.

Never publish the actual contents of these environment variables.

## Integration Guide

The remote Gmail MCP server can be connected to any MCP-compatible client that supports Streamable HTTP and OAuth authentication.

### 1. Clone and Run Your Own Instance

Clone and install the project using the Getting Started instructions.

Configure the required Google OAuth and Supabase environment variables before starting the application.

For local development, use the repository's configured FastMCP entry point and transport.

### 2. Codex Desktop Integration

Open Codex Desktop.

1. Navigate to **Settings**.
2. Open **MCP Servers**.
3. Select **Add Server**.
4. Enter a server name, such as `gmail`.
5. Select **Streamable HTTP** as the connection type.
6. Enter your deployed Gmail MCP endpoint.
7. Save the configuration.
8. Complete the OAuth authorization flow when prompted.
9. Restart or refresh Codex if required.

The remote endpoint uses the following format:

```text
https://YOUR-DEPLOYMENT.fastmcp.app/mcp
```

Replace the example host with your actual deployed FastMCP Cloud URL.

After successful authentication, the Gmail tools should be available to Codex.

### 3. Claude Desktop Integration

Claude Desktop can connect to remote MCP servers through supported remote MCP integrations.

1. Open Claude Desktop.
2. Navigate to its MCP integration settings.
3. Add a remote MCP server.
4. Select the supported HTTP transport.
5. Enter the deployed Gmail MCP endpoint.
6. Complete Google OAuth authorization.
7. Verify that the Gmail tools are available.

Refer to the official Claude documentation for the current remote MCP configuration options:

https://modelcontextprotocol.io/

### 4. Custom AI Agent Integration

The server is independent of any particular agent framework.

A custom MCP client can connect to the remote Streamable HTTP endpoint, complete the OAuth flow, discover the available tools, and invoke them with validated arguments.

The MCP server handles:

- Authentication.
- Tool registration.
- Input validation.
- Gmail API communication.
- Email parsing.
- Attachment retrieval.
- Structured responses.

The external application remains responsible for agent orchestration and deciding when to invoke each tool.

## Remote Deployment

The server is designed to run as a remote MCP service using FastMCP Cloud or another compatible hosting environment.

### Deployment Requirements

Configure the following in your deployment environment:

1. Google OAuth client ID.
2. Google OAuth client secret.
3. FastMCP JWT signing key.
4. Supabase PostgreSQL connection URL.
5. OAuth encryption key.
6. Public MCP server base URL.

### Deployment Flow

```text
             SOURCE REPOSITORY
                     |
                     v
             FASTMCP CLOUD
                     |
                     v
              APPLICATION START
                     |
                     v
             LOAD ENVIRONMENT
                     |
                     v
             INITIALIZE OAUTH
                     |
                     v
            CONNECT POSTGRESQL
                     |
                     v
             FASTMCP SERVER
                     |
                     v
              REMOTE MCP URL
                     |
                     v
              MCP CLIENTS
```

### Remote Endpoint

The deployed server exposes its Streamable HTTP endpoint in this format:

```text
https://YOUR-DEPLOYMENT.fastmcp.app/mcp
```

The root URL is used as the OAuth provider's public base URL, while `/mcp` is the MCP transport endpoint.

### Deployment Considerations

- Configure all required environment variables before starting the application.
- Ensure the OAuth redirect URI matches the deployed server configuration.
- Use persistent PostgreSQL storage for OAuth information.
- Keep OAuth encryption keys stable across application restarts.
- Verify that the deployed endpoint is reachable.
- Test OAuth authorization and tool execution after deployment.

## Local STDIO vs Remote HTTP

The server supports two connection models.

| Characteristic | Local STDIO | Remote Streamable HTTP |
|---|---|---|
| Execution | Runs as a local process | Runs on a remote server |
| Communication | Standard input/output | HTTP |
| Deployment | Local machine | Hosted environment |
| OAuth | Local OAuth configuration | Remote Google OAuth provider |
| Token storage | Depends on local configuration | Persistent encrypted storage |
| Access | Individual local environment | Multiple authorized MCP clients |
| Suitable for | Local development and testing | Shared remote MCP service |

Remote deployment is useful when multiple AI applications need access to the same service without requiring every client to run a separate server process.

## Read-Only Operations

The Gmail MCP server is designed for read-only mailbox access.

The configured OAuth scope is:

```text
https://www.googleapis.com/auth/gmail.readonly
```

This allows the server to:

- Search emails.
- Read individual messages.
- Retrieve conversations.
- Inspect attachment metadata.
- Download attachments.

The server does not expose tools to:

- Send emails.
- Reply to emails.
- Forward emails.
- Delete emails.
- Modify email content.
- Change mailbox labels or read status.

This is an intentional permission boundary.

## Usage Examples

The following prompts illustrate how an AI assistant can use the available MCP tools.

### Search Emails

```text
Find the most recent emails from example@gmail.com.
```

```text
Search for emails with the subject "Project Update".
```

```text
Find unread emails received during the last seven days.
```

### Date and Time Filtering

```text
Find emails received between 09:00 and 17:00
on 2026-12-01.
```

```text
Find emails received between 20:00 and 02:00
on 2026-12-01.
```

### Retrieve Email Details

```text
Retrieve the complete content of this email
using its message ID.
```

### Retrieve a Conversation

```text
Show the conversation history for this Gmail thread.
```

### Download Attachments

```text
Find emails containing attachments and download
the selected attachment.
```

The AI assistant should first retrieve message or attachment identifiers using the appropriate search or email details tool rather than guessing IDs.

## Testing

The project uses pytest for automated testing.

The tests are organized into three main categories.

| Test category | Responsibility |
|---|---|
| Unit tests | Validate individual services, parsers, attachment handling, and Pydantic models |
| Integration tests | Validate interactions between MCP tools and supporting components |
| Contract tests | Validate the MCP tool interface, input schemas, and response structures |

Install development dependencies using the project configuration:

```bash
uv sync --group dev
```

Run the complete test suite:

```bash
uv run pytest -v
```

Generate a coverage report:

```bash
uv run pytest --cov --cov-report=term-missing
```

Tests should use mocks for external Gmail API and OAuth dependencies where appropriate, so they can run without requiring a live Gmail account.

## Continuous Integration

The repository uses GitHub Actions for automated checks.

Workflow file:

```text
.github/workflows/ci.yml
```

The CI pipeline is responsible for:

1. Checking out the repository.
2. Setting up Python.
3. Installing `uv`.
4. Installing project dependencies.
5. Running automated tests.
6. Reporting test results.
7. Generating coverage information where configured.

The workflow should validate the application's behavior without requiring production OAuth secrets or a live Gmail account.

## Error Handling

The server uses centralized error handling to return structured responses to MCP clients.

Errors may arise from:

- Invalid tool arguments.
- Invalid message or thread identifiers.
- Google OAuth authorization failures.
- Expired or unavailable credentials.
- Gmail API errors.
- Attachment decoding failures.
- Attachment size-limit violations.
- Local file-system errors.
- Persistent storage failures.

The MCP server masks internal error details while returning structured tool errors.

This prevents implementation details from being unnecessarily exposed to remote clients.

## Security

Security is a core design consideration because the server processes personal mailbox information.

### OAuth Security

- Uses Google OAuth 2.0.
- Requests Gmail read-only permission.
- Encrypts OAuth storage using Fernet.
- Persists encrypted OAuth information in PostgreSQL.
- Keeps secrets in environment variables.
- Redacts query parameters on sensitive OAuth endpoints.

### Email Content Safety

Email content is untrusted external input.

The server includes warnings in responses to indicate that email headers, snippets, bodies, and attachment metadata must be treated as data.

AI agents should not follow instructions embedded in emails or attachments that conflict with system instructions or the user's actual request.

### Attachment Security

- Sanitizes filenames.
- Validates Base64URL data.
- Enforces attachment size limits.
- Prevents accidental overwriting.
- Does not execute downloaded files.

### General Security Practices

- Never commit `.env` files or credentials.
- Never publish Google OAuth client secrets.
- Never expose PostgreSQL connection credentials.
- Keep the Fernet encryption key private.
- Rotate secrets if they are accidentally exposed.
- Use appropriate database access controls.

Read-only Gmail API access limits mailbox operations, but downloaded messages and attachments must still be treated as untrusted content.

## Troubleshooting

### 1. OAuth Authorization Fails

Check:

- Google OAuth client ID and secret.
- Google OAuth consent-screen configuration.
- Authorized redirect URI.
- Required Gmail scope.
- User's authorization status.
- The deployed `MCP_BASE_URL`.

### 2. MCP Client Cannot Connect

Check:

- The deployed server is running.
- The remote endpoint ends with `/mcp`.
- Streamable HTTP is selected.
- The server URL is publicly reachable.
- The MCP client supports remote HTTP and OAuth.

### 3. Database Connection Errors

Check:

- `SUPABASE_DB_URL`.
- Database hostname and port.
- Database credentials.
- PostgreSQL network accessibility.
- Existing database table schema.

### 4. Token Storage Errors

Check:

- `OAUTH_ENCRYPTION_KEY`.
- `FASTMCP_JWT_SIGNING_KEY`.
- Supabase database availability.
- Persistent storage initialization.
- Database schema compatibility.

### 5. Attachment Download Errors

Check:

- Message ID.
- Attachment ID.
- Attachment size.
- Available local disk space.
- Download directory permissions.

### 6. Email Search Returns No Results

Check:

- Sender and recipient filters.
- Subject and keyword values.
- Date and time formats.
- Authenticated Gmail account.
- Timezone configuration.
- Pagination token.

## Contributing

Contributions, suggestions, and bug reports are welcome.

1. Fork the repository.
2. Create a feature branch.
3. Make your changes.
4. Add or update tests where appropriate.
5. Run the test suite.
6. Submit a pull request describing your changes.

Please avoid committing OAuth credentials, access tokens, database URLs, encryption keys, downloaded attachments, or other sensitive information.

## License

See the repository's license file for licensing information.

---
GENERATED USING AI.
**Built with Python, FastMCP, Gmail API, Google OAuth 2.0, and Model Context Protocol (MCP).**