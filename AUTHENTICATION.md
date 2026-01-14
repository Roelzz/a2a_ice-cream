# Azure AD Authentication Guide

**Complete enterprise authentication setup for the A2A Ice Cream Agent**

This guide covers everything you need to know about implementing Azure AD authentication for your A2A agent, including Microsoft Copilot Studio integration.

---

## Table of Contents

- [Overview](#overview)
- [Authentication Modes](#authentication-modes)
- [Authentication Methods](#authentication-methods-explained)
- [Setup Guide](#azure-ad-authentication)
- [Custom Connector Configuration](#step-8-configure-custom-connector-for-microsoft-copilot-studio)
- [Testing](#testing-your-authentication-setup)
- [Troubleshooting](#common-issues-and-solutions)
- [Technical Deep Dive](#how-authentication-works---technical-deep-dive)

---

## Overview

The agent supports optional Azure AD authentication for enterprise security with **two authentication methods**:

1. **OAuth 2.0 JWT Tokens** - Standard authentication using Bearer tokens (for direct API calls, testing, non-MCS clients)
2. **Microsoft Copilot Studio Headers** - Identity passed through custom headers (for MCS A2A calls through API Management)

Both methods provide equivalent security and are automatically supported when `AUTH_MODE=microsoft`.

## Authentication Modes

Configure authentication using the `AUTH_MODE` environment variable:

| Mode | Description | Use Case |
|------|-------------|----------|
| `no-auth` | No authentication (default) | Local development, testing |
| `microsoft` | Azure AD authentication (OAuth + MCS headers) | Production, enterprise deployment, MCS integration |

## Authentication Flow

```mermaid
flowchart TD
    A[Incoming Request] --> B{AUTH_MODE?}
    B -->|no-auth| C[✓ Allow Request]
    B -->|microsoft| D{Check Auth Method}

    D --> E{Authorization<br/>Header?}
    E -->|Yes| F[Extract JWT Token]
    F --> G{Validate JWT}
    G -->|Valid| H[✓ Authenticated via OAuth]
    G -->|Invalid| I[✗ 401 Unauthorized]

    E -->|No| J{MCS Headers<br/>Present?}
    J -->|Yes| K[Extract Principal ID<br/>& Tenant ID]
    K --> L{Tenant<br/>Matches?}
    L -->|Yes| M[✓ Authenticated via MCS]
    L -->|No| I
    J -->|No| I

    H --> N[Process Request]
    M --> N
    C --> N
```

## Authentication Methods Explained

### Method 1: OAuth 2.0 JWT Tokens (Standard)

**When Used:**
- Direct API calls from Azure CLI, Postman, curl, etc.
- Custom connector test functionality in Power Platform
- Any client that can obtain and send Azure AD tokens

**How It Works:**
1. Client obtains JWT access token from Azure AD
2. Client sends token in `Authorization: Bearer <token>` header
3. Agent validates token signature using Azure AD public keys (JWKS)
4. Agent validates audience, issuer, and expiration
5. If valid, extracts user identity from token claims

**What Gets Validated:**
- Token signature (cryptographic verification)
- Audience (`aud` claim) - must match configured audiences
- Issuer (`iss` claim) - must be from your Azure AD tenant
- Expiration (`exp` claim) - token must not be expired

### Method 2: Microsoft Copilot Studio Headers

**When Used:**
- Microsoft Copilot Studio calling your agent through A2A protocol
- Requests routed through Azure API Management

**How It Works:**
1. User authenticates to Microsoft Copilot Studio
2. MCS calls your agent through API Management
3. API Management adds identity headers to the request:
   - `x-ms-client-principal-id`: User's object ID in Azure AD
   - `x-ms-client-tenant-id`: User's tenant ID
   - `x-ms-client-object-id`: User's object ID (alternate)
   - `x-ms-entra-agent-name`: Agent/user display name
4. Agent validates tenant ID matches `AZURE_AD_TENANT_ID`
5. If valid, creates authenticated user from header information

**Security Note:**
- These headers cannot be spoofed by end users
- Headers are set by Microsoft API Management infrastructure only
- Tenant validation ensures requests are from your organization

**Why MCS Uses Headers Instead of OAuth:**
- MCS handles OAuth authentication with the user upfront
- For A2A calls through API Management, MCS uses header-based identity propagation
- This is a Microsoft platform design decision for service-to-service calls

### No Authentication Mode (Default)

```bash
AUTH_MODE=no-auth
```

In this mode:
- No authentication headers required
- Users can identify as "Gary" for restock operations
- Suitable for local development and testing

---

## Azure AD Authentication

### Prerequisites

1. **Azure AD Tenant**: You need an Azure Active Directory tenant
2. **App Registration**: Register your agent as an Azure AD application
3. **API Permissions**: Configure appropriate permissions

### Step 1: Register Application in Azure AD

1. Go to [Azure Portal](https://portal.azure.com/) → Azure Active Directory
2. Navigate to **App registrations** → **New registration**
3. Configure:
   - **Name**: "Ice Cream Agent" (or your preferred name)
   - **Supported account types**:
     - Choose "Accounts in this organizational directory only (Single tenant)" for enterprise use
     - Or "Accounts in any organizational directory (Multi-tenant)" if multiple orgs will use it
   - **Redirect URI**: **Leave blank** (this is an API, not a web app)
4. Click **Register**

After registration, you'll see the Overview page with your app's IDs.

### Step 2: Expose an API (Critical for A2A!)

This step makes your agent accessible to other applications.

1. In your app registration, go to **Expose an API**
2. Click **"Set"** next to "Application ID URI"
   - Azure will suggest: `api://{client-id}`
   - Accept the suggested value (or customize if needed)
   - Click **Save**

3. Click **"Add a scope"** to create an API scope:
   - **Scope name**: `access_as_user` (or `agent.use`)
   - **Who can consent**: Admins and users
   - **Admin consent display name**: "Access Ice Cream Agent"
   - **Admin consent description**: "Allows the app to access the Ice Cream A2A Agent on behalf of the signed-in user"
   - **User consent display name**: "Access Ice Cream Agent"
   - **User consent description**: "Allows the app to access the Ice Cream Agent on your behalf"
   - **State**: Enabled
   - Click **Add scope**

Your full scope will be: `api://{client-id}/access_as_user`

**Important**: This Application ID URI is what client apps (like Microsoft Copilot Studio) will use to request tokens for your agent.

### Step 3: Configure API Permissions

These permissions allow the agent to extract user identity from tokens.

1. In your app registration, go to **API permissions**
2. Click **Add a permission** → **Microsoft Graph**
3. Select **Delegated permissions**
4. Add these permissions:
   - `User.Read` - Read user profile
   - `email` - View users' email address
   - `profile` - View users' basic profile
5. Click **Add permissions**
6. Click **Grant admin consent for {your organization}** (requires Global Admin role)

### Step 4: Get Configuration Values

From your app registration **Overview** page, copy these values:

| Azure AD Field | Copy To | Notes |
|----------------|---------|-------|
| **Directory (tenant) ID** | `AZURE_AD_TENANT_ID` | Your organization's tenant ID |
| **Application (client) ID** | `AZURE_AD_CLIENT_ID` | Your agent's unique identifier |
| **Application (client) ID** | `AZURE_AD_AUDIENCE` | Same as client ID (validates token audience) |
| (Constructed) | `AZURE_AD_ISSUER` | `https://login.microsoftonline.com/{TENANT_ID}/v2.0` |

**Example from Overview page:**
```
Application (client) ID: 1e5ee70f-eb2f-42c7-ab71-3874b43a02ca
Directory (tenant) ID: efb073bb-283b-4757-a252-22af963721bc
Object ID: f3f4a1fa-60e9-438a-81e0-ca8c61cb2eab (not needed)
```

### Step 5: Configure Environment Variables

Add these to your `.env` file:

```bash
# Enable Azure AD authentication
AUTH_MODE=microsoft

# Azure AD Configuration
AZURE_AD_TENANT_ID=12345678-1234-1234-1234-123456789012
AZURE_AD_CLIENT_ID=87654321-4321-4321-4321-210987654321

# Audience: Support multiple audiences (comma-separated)
# - Your agent's client ID (for direct API calls)
# - https://apihub.azure.com (for Power Platform connector test mechanism)
AZURE_AD_AUDIENCE=87654321-4321-4321-4321-210987654321,https://apihub.azure.com

# Issuer: Support both v2.0 and v1.0 tokens (comma-separated)
# - v2.0 issuer (primary)
# - v1.0 issuer (for compatibility with some Microsoft services)
AZURE_AD_ISSUER=https://login.microsoftonline.com/12345678-1234-1234-1234-123456789012/v2.0,https://sts.windows.net/12345678-1234-1234-1234-123456789012/
```

**Configuration Notes:**

- **Multiple Audiences**: The agent accepts tokens with either audience:
  - Your agent's client ID: For direct API calls (Azure CLI, Postman, custom clients)
  - `https://apihub.azure.com`: For Power Platform custom connector test functionality
  - Both audiences are cryptographically validated - this doesn't reduce security

- **Multiple Issuers**: The agent accepts tokens from either issuer URL:
  - v2.0 endpoint (`login.microsoftonline.com/.../v2.0`): Modern Azure AD tokens
  - v1.0 endpoint (`sts.windows.net/.../`): Legacy tokens from some Microsoft services
  - Both issuers are from your tenant - this doesn't reduce security

- **Why Both?**: Different Microsoft services and authentication flows may use different token versions. Supporting both ensures compatibility while maintaining security through tenant validation.

### Step 6: Configure Client Applications

Client apps (like Microsoft Copilot Studio) need permission to call your agent.

#### Option A: User Tokens (Delegated Flow) - Recommended for MCS

For client apps that call on behalf of signed-in users:

1. **In the client app's registration**:
   - Go to **API permissions** → **Add a permission** → **My APIs**
   - Select "Ice Cream Agent" (your agent's registration)
   - Select **Delegated permissions**
   - Check the scope you created (e.g., `access_as_user`)
   - Click **Add permissions**
   - Click **Grant admin consent**

2. **Client requests token with your API scope**:
   ```
   Scope: api://{your-agent-client-id}/access_as_user
   ```

#### Option B: App-Only Authentication (Service-to-Service)

For client apps that call without a user (background services):

1. **In YOUR agent's app registration**:
   - Go to **App roles** → **Create app role**:
     - **Display name**: "Agent Access"
     - **Allowed member types**: Applications
     - **Value**: `Agent.Use`
     - **Description**: "Allows applications to access the agent"

2. **In the client app's registration**:
   - Go to **API permissions** → **Add a permission** → **My APIs**
   - Select your agent → **Application permissions**
   - Select the app role you created (`Agent.Use`)
   - Click **Add permissions**
   - Click **Grant admin consent**

3. **Client requests token**:
   ```
   Scope: api://{your-agent-client-id}/.default
   ```

#### Microsoft Copilot Studio Integration

If integrating with MCS:

1. In MCS, configure your skill/agent connection with:
   - **Authentication type**: OAuth 2.0
   - **Authority**: `https://login.microsoftonline.com/{tenant-id}`
   - **Client ID**: Your agent's client ID
   - **Scope**: `api://{agent-client-id}/access_as_user`

2. MCS will handle token acquisition automatically - users authenticate once, MCS gets tokens for your agent

### Step 7: Obtain and Test Tokens

#### Method 1: Azure CLI (Quick Test)

**First, authorize Azure CLI to access your agent:**

1. Go to Azure Portal → Azure Active Directory → App registrations
2. Select your agent app registration
3. Navigate to **Expose an API** in the left sidebar
4. Scroll down to **Authorized client applications** section
5. Click **Add a client application**
6. Enter the Azure CLI application ID: `04b07795-8ddb-461a-bbee-02f9e1bf7b46`
7. Check the box next to your scope (e.g., `access_as_user`)
8. Click **Add application**

**Then get a token:**

```bash
# Login to Azure (if not already logged in)
az login

# Get token for your agent
TOKEN=$(az account get-access-token \
  --resource api://1e5ee70f-eb2f-42c7-ab71-3874b43a02ca \
  --query accessToken \
  --output tsv)

# Display token (first 50 chars)
echo "Token acquired: ${TOKEN:0:50}..."

# Test with health endpoint
curl -X GET https://testing.roelschenk.com/health \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json"
```

**Note**: Replace `api://1e5ee70f-eb2f-42c7-ab71-3874b43a02ca` with your actual Application ID URI and `https://testing.roelschenk.com` with your agent URL.

#### Method 2: Using MSAL (Python)

```python
from msal import ConfidentialClientApplication

# For service-to-service (app-only)
app = ConfidentialClientApplication(
    client_id="<your-client-app-id>",
    client_credential="<your-client-secret>",
    authority="https://login.microsoftonline.com/<tenant-id>"
)

# Request token for your agent
result = app.acquire_token_for_client(
    scopes=["api://<your-agent-client-id>/.default"]
)

if "access_token" in result:
    access_token = result["access_token"]
    print(f"Token: {access_token}")
else:
    print(f"Error: {result.get('error_description')}")
```

#### Method 3: Using Postman

1. Create new request → Authorization tab
2. Type: OAuth 2.0
3. Configure:
   - Grant Type: Client Credentials
   - Access Token URL: `https://login.microsoftonline.com/{tenant-id}/oauth2/v2.0/token`
   - Client ID: Your client app's ID
   - Client Secret: Your client app's secret
   - Scope: `api://{your-agent-client-id}/.default`
4. Click "Get New Access Token"

#### Test Without Token (Should Return 401)

```bash
curl -X POST http://localhost:2009/ \
  -H "Content-Type: application/json" \
  -d '{
    "jsonrpc": "2.0",
    "id": "test-1",
    "method": "message/send",
    "params": {
      "message": {
        "role": "user",
        "parts": [{"kind": "text", "text": "What flavors do you have?"}],
        "messageId": "msg-1"
      }
    }
  }'
```

**Expected response:**
```json
{
  "error": "Unauthorized",
  "message": "Valid Azure AD authentication required. Please provide a valid JWT token in the Authorization header.",
  "auth_mode": "microsoft"
}
```

#### Test With Valid Token (Should Succeed)

```bash
# Replace YOUR_TOKEN_HERE with actual token
curl -X POST http://localhost:2009/ \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_TOKEN_HERE" \
  -d '{
    "jsonrpc": "2.0",
    "id": "test-1",
    "method": "message/send",
    "params": {
      "message": {
        "role": "user",
        "parts": [{"kind": "text", "text": "What flavors do you have?"}],
        "messageId": "msg-1"
      }
    }
  }'
```

**Expected**: Agent responds with flavor list, and logs show:
```
Successfully authenticated user: John Doe (john.doe@company.com)
Received message: What flavors do you have?
```

### Step 8: Configure Custom Connector for Microsoft Copilot Studio

If you're integrating with Microsoft Copilot Studio, you need to create a custom connector with proper OAuth configuration.

#### Custom Connector Swagger Definition

Here's the complete, working Swagger 2.0 definition for your custom connector:

```yaml
swagger: '2.0'
info:
  title: A2A Ice Cream Agent
  description: Ice cream agent with Azure AD authentication
  version: '1.0'
host: testing.roelschenk.com  # Replace with your agent URL (no https://)
basePath: /
schemes:
  - https
consumes: []
produces: []
paths:
  /:
    post:
      responses:
        default:
          description: default
          schema: {}
      x-ms-agentic-protocol: a2a-1.0
      x-ms-a2a-card-endpoint: https://testing.roelschenk.com/  # Replace with your agent URL
      x-ms-a2a-card-json: |
        null
      operationId: InvokeA2A
      tags:
        - A2A
      summary: Ice Cream Agent
      description: A2A ice cream agent with Azure AD authentication
parameters: {}
responses: {}
tags: []
securityDefinitions:
  oauth2-auth:
    type: oauth2
    flow: accessCode
    # CRITICAL: Use v2.0 token endpoint (not authorize endpoint!)
    authorizationUrl: https://login.microsoftonline.com/{YOUR-TENANT-ID}/oauth2/v2.0/authorize
    tokenUrl: https://login.microsoftonline.com/{YOUR-TENANT-ID}/oauth2/v2.0/token
    scopes:
      # Each scope must be on a separate line with a description
      api://{YOUR-CLIENT-ID}/access_as_user: Access the ice cream agent API
      openid: OpenID Connect
      profile: User profile information
    # Microsoft-specific extension to specify the resource URL for tokens
    x-ms-openapi-oauth2-resource: api://{YOUR-CLIENT-ID}
security:
  - oauth2-auth:
    - api://{YOUR-CLIENT-ID}/access_as_user
    - openid
    - profile
```

**Replace these placeholders:**
- `{YOUR-TENANT-ID}`: Your Azure AD tenant ID
- `{YOUR-CLIENT-ID}`: Your agent's application (client) ID
- `testing.roelschenk.com`: Your agent's domain

#### Swagger Configuration Explained

**Critical Fields:**

1. **tokenUrl** (Line ~29):
   ```yaml
   tokenUrl: https://login.microsoftonline.com/{TENANT-ID}/oauth2/v2.0/token
   ```
   - **MUST** point to `/oauth2/v2.0/token` (the token endpoint)
   - **NOT** `/oauth2/authorize` (that's for authorization, not tokens)
   - Use your **tenant ID**, not `common`
   - This is where MCS exchanges authorization codes for access tokens

2. **authorizationUrl** (Line ~28):
   ```yaml
   authorizationUrl: https://login.microsoftonline.com/{TENANT-ID}/oauth2/v2.0/authorize
   ```
   - Use v2.0 endpoint for modern Azure AD features
   - Use your tenant ID for single-tenant apps
   - This is where users are redirected to sign in

3. **scopes** (Lines ~31-34):
   ```yaml
   scopes:
     api://{CLIENT-ID}/access_as_user: Access the ice cream agent API
     openid: OpenID Connect
     profile: User profile information
   ```
   - **Each scope on a separate line** with colon and description
   - **NOT** all scopes in one line like: `api://... openid profile: description`
   - The key is the scope, the value is the description

4. **x-ms-openapi-oauth2-resource** (Line ~36):
   ```yaml
   x-ms-openapi-oauth2-resource: api://{YOUR-CLIENT-ID}
   ```
   - Microsoft-specific extension that tells Power Platform what resource to request tokens for
   - Should match your agent's Application ID URI
   - Without this, tokens may have wrong audience

#### Common Swagger Mistakes

| ❌ Wrong | ✓ Correct | Why |
|---------|-----------|-----|
| `tokenUrl: https://login.windows.net/common/oauth2/authorize` | `tokenUrl: https://login.microsoftonline.com/{tenant-id}/oauth2/v2.0/token` | Wrong endpoint (authorize vs token), old domain, missing tenant |
| `authorizationUrl: .../common/...` | `authorizationUrl: .../{tenant-id}/...` | Using `common` can cause tenant validation issues |
| `scopes:`<br/>`  "api://... openid": "description"` | `scopes:`<br/>`  api://.../access_as_user: Access API`<br/>`  openid: OpenID Connect` | Scopes must be separate, not combined in one key |
| Missing `x-ms-openapi-oauth2-resource` | Include `x-ms-openapi-oauth2-resource: api://{client-id}` | Without this, tokens may have wrong audience |

#### Redirect URI Configuration

After creating the custom connector, MCS will require a redirect URI. Add this to your Azure AD app:

1. Go to Azure Portal → Your app registration → **Authentication**
2. Click **Add a platform** → **Web**
3. Add this redirect URI:
   ```
   https://global.consent.azure-apim.net/redirect/{CONNECTOR-PATH}
   ```

   The exact URI will be shown in the error message when you first try to authenticate. It will look like:
   ```
   https://global.consent.azure-apim.net/redirect/crf88-5fa2a-20ice-2dcream-20msft-2dauth-5f1c07dfbb1d31a944
   ```
4. Click **Save**

#### MCS A2A Agent Connection Configuration

When configuring your Copilot's connection to the agent, use this YAML structure:

**✓ Correct:**
```yaml
action:
  kind: InvokeExternalAgentTaskAction
  connectionReference: copilots_header....shared_connector....connection_id
  connectionProperties:
    name: copilots_header....shared_connector....connection_id
  operationDetails:
    kind: AgentToAgentProtocolMetadata
    operationId: InvokeA2A
```

**❌ Avoid:**
```yaml
connectionProperties:
  mode: Invoker  # Don't use this - prevents proper auth flow
```

**Note**: Despite configuring OAuth in the Swagger, **MCS will use header-based authentication** (not OAuth tokens) when calling your agent through A2A. The OAuth configuration is still needed for:
- Custom connector test functionality
- Proper connection setup in Power Platform
- Identity validation by MCS infrastructure

This is by design - MCS handles OAuth authentication with users, then propagates identity through headers for service-to-service A2A calls.

### Setup Checklist

Use this checklist to verify your Azure AD configuration:

- [ ] **App Registration Created**
  - Name set (e.g., "Ice Cream A2A Agent")
  - Single tenant or multi-tenant selected
  - No redirect URI configured

- [ ] **API Exposed**
  - Application ID URI set: `api://{client-id}`
  - API scope created: `access_as_user` or `agent.use`
  - Scope enabled

- [ ] **API Permissions Configured**
  - Microsoft Graph permissions added: `User.Read`, `email`, `profile`
  - Admin consent granted (green checkmarks visible)

- [ ] **Configuration Values Copied**
  - `AZURE_AD_TENANT_ID` = Directory (tenant) ID
  - `AZURE_AD_CLIENT_ID` = Application (client) ID
  - `AZURE_AD_AUDIENCE` = Application (client) ID
  - `AZURE_AD_ISSUER` = `https://login.microsoftonline.com/{tenant-id}/v2.0`
  - Values added to `.env` file
  - `AUTH_MODE=microsoft` set in `.env`

- [ ] **Client App Configured** (if applicable)
  - Client app has permission to access your agent
  - Admin consent granted for client app
  - Correct scope configured in client

- [ ] **Testing Complete**
  - Agent starts successfully with Azure AD config logged
  - Health endpoint accessible: `curl http://localhost:2009/health`
  - Request without token returns 401
  - Request with valid token succeeds
  - User identity logged in agent logs

---

## Common Issues and Solutions

### General Authentication Issues

**Issue**: "AZURE_AD_TENANT_ID and AZURE_AD_CLIENT_ID required when AUTH_MODE=microsoft"
- **Solution**: Check `.env` file has correct values without extra spaces or quotes
- Ensure environment variables are loaded (restart agent after changing `.env`)

**Issue**: "JWT token expired"
- **Solution**: Tokens expire (typically after 1 hour)
- Client must refresh token and retry
- This is normal OAuth behavior

**Issue**: "Invalid audience. Expected: {your-client-id}"
- **Root Cause**: Token was requested for wrong resource
- **Solution**: Client should request token with scope: `api://{your-agent-client-id}/access_as_user`
- **For connector tests**: Add `https://apihub.azure.com` to `AZURE_AD_AUDIENCE` (comma-separated)

**Issue**: "Invalid issuer. Expected: https://login.microsoftonline.com/{tenant-id}/v2.0"
- **Root Cause**: Token from different tenant or wrong issuer URL in `.env`
- **Solution**: Verify `AZURE_AD_ISSUER` matches your tenant ID
- **For compatibility**: Support both v1.0 and v2.0 issuers (comma-separated)

### Microsoft Copilot Studio (MCS) Issues

**Issue**: MCS returns "HTTP error with code 401" even though OAuth is configured and connector test works
- **Root Cause**: MCS doesn't send OAuth tokens in Authorization header for A2A calls through API Management
- **Symptoms**:
  - Connector test succeeds (shows "Authenticated")
  - Actual Copilot calls fail with 401
  - Agent logs show "No Authorization header found"
- **Solution**: Ensure your agent supports MCS header-based authentication (built-in since agent v1.1.0)
- **What to check**:
  - Agent logs should show: `Authenticated via MCS headers: copilots_header... (principal: ...)`
  - NOT: `No Authorization header found`
  - Verify `AUTH_MODE=microsoft` is set in `.env`
- **Why this happens**: MCS authenticates users upfront, then propagates identity through custom headers (`x-ms-client-principal-id`, `x-ms-client-tenant-id`) for service-to-service calls

**Issue**: Connector test works but Copilot calls get 401
- **Root Cause**: Connector test uses OAuth (Authorization header), Copilot uses MCS headers
- **Solution**: This is expected behavior - ensure dual authentication is configured
- **Verification**: Check agent startup logs show both audiences and both issuers configured

**Issue**: "No valid authentication found (no OAuth token or MCS headers)"
- **Root Cause**: Neither authentication method provided valid credentials
- **Check for OAuth**:
  - Is `Authorization: Bearer <token>` header present?
  - Is token valid (not expired)?
  - Does token have correct audience and issuer?
- **Check for MCS**:
  - Are `x-ms-client-principal-id` and `x-ms-client-tenant-id` headers present?
  - Does tenant ID match `AZURE_AD_TENANT_ID` in `.env`?

**Issue**: Azure AD error "AADSTS650057: Invalid resource" when testing with Azure CLI
- **Root Cause**: Azure CLI app doesn't have permission to access your agent's API
- **Solution**: Authorize Azure CLI in your agent's app registration:
  1. Go to Azure Portal → Your app → **Expose an API**
  2. Scroll to **Authorized client applications**
  3. Click **Add a client application**
  4. Enter Azure CLI app ID: `04b07795-8ddb-461a-bbee-02f9e1bf7b46`
  5. Check your API scope and click **Add**

**Issue**: Azure AD error "AADSTS50011: The redirect URI... does not match"
- **Root Cause**: Missing redirect URI for custom connector in Azure AD
- **Solution**: Add the redirect URI shown in the error message
  1. Go to Azure Portal → Your app → **Authentication**
  2. Add the exact URI from the error (e.g., `https://global.consent.azure-apim.net/redirect/...`)
  3. Click **Save**
  4. Wait 1-2 minutes for propagation
  5. Try authentication again

### Custom Connector Swagger Issues

**Issue**: Custom connector OAuth fails - wrong token endpoint
- **Root Cause**: `tokenUrl` pointing to authorize endpoint instead of token endpoint
- **Solution**: Ensure Swagger has:
  ```yaml
  tokenUrl: https://login.microsoftonline.com/{tenant-id}/oauth2/v2.0/token
  ```
  NOT: `https://login.windows.net/common/oauth2/authorize`

**Issue**: Swagger validation error "Security scope definition... could not be resolved"
- **Root Cause**: Scopes incorrectly formatted (all on one line or duplicated)
- **Solution**: Format scopes correctly:
  ```yaml
  scopes:
    api://{client-id}/access_as_user: Description here
    openid: OpenID Connect
    profile: User profile
  ```
  NOT: `"api://... openid profile": "description"`

**Issue**: Tokens have wrong audience (`https://apihub.azure.com` instead of agent ID)
- **Root Cause**: Missing `x-ms-openapi-oauth2-resource` in Swagger
- **Solution**: Add Microsoft extension to Swagger:
  ```yaml
  securityDefinitions:
    oauth2-auth:
      # ... other fields ...
      x-ms-openapi-oauth2-resource: api://{your-client-id}
  ```
- **Workaround**: Configure agent to accept both audiences (already done if using recommended `.env` config)

**Issue**: Error fetching JWKS keys
- **Solution**: Check internet connectivity and firewall rules
- Ensure agent can reach `https://login.microsoftonline.com/`

---

## How Authentication Works - Technical Deep Dive

When `AUTH_MODE=microsoft`, the agent accepts authentication through **two methods** automatically:

### OAuth 2.0 Flow (Direct API Calls)

```mermaid
sequenceDiagram
    participant User
    participant Client as Client App<br/>(Azure CLI, Postman, etc.)
    participant AzureAD as Azure AD
    participant Agent as Ice Cream Agent

    User->>Client: Initiate request
    Client->>AzureAD: Request access token<br/>(scope: api://{agent-id}/access_as_user)
    AzureAD->>User: Redirect to login (if needed)
    User->>AzureAD: Authenticate
    AzureAD->>Client: Return JWT access token<br/>(aud: agent-id, iss: tenant)
    Client->>Agent: POST / <br/>Authorization: Bearer <token>
    Agent->>AzureAD: Fetch JWKS public keys (cached)
    Agent->>Agent: Validate JWT signature
    Agent->>Agent: Verify audience, issuer, expiration
    Agent->>Agent: Extract user identity (name, email, oid)
    Agent->>Client: ✓ 200 OK - Process request
```

**What the Agent Validates:**
1. **Signature**: Token was signed by Azure AD (cryptographic verification using JWKS)
2. **Audience**: Token's `aud` claim matches configured audience(s)
3. **Issuer**: Token's `iss` claim matches configured issuer(s)
4. **Expiration**: Token's `exp` claim is in the future
5. **Tenant**: Token is from your Azure AD tenant

### MCS Header Flow (Copilot Studio A2A)

```mermaid
sequenceDiagram
    participant User
    participant MCS as Microsoft<br/>Copilot Studio
    participant APIM as Azure API<br/>Management
    participant Agent as Ice Cream Agent

    User->>MCS: Authenticate to MCS
    MCS->>MCS: User authenticated ✓
    User->>MCS: Send message to Copilot
    MCS->>MCS: Copilot calls A2A agent
    MCS->>APIM: POST /<br/>x-ms-client-principal-id: {user-oid}<br/>x-ms-client-tenant-id: {tenant-id}
    Note over MCS,APIM: NO Authorization header<br/>(headers instead of OAuth)
    APIM->>Agent: Forward request with headers
    Agent->>Agent: Check Authorization header<br/>(not present)
    Agent->>Agent: Check MCS headers<br/>(present ✓)
    Agent->>Agent: Validate tenant matches<br/>AZURE_AD_TENANT_ID
    Agent->>Agent: Extract user identity<br/>(principal-id, agent-name)
    Agent->>APIM: ✓ 200 OK - Process request
    APIM->>MCS: Return response
    MCS->>User: Display response
```

**What the Agent Validates:**
1. **Tenant ID**: `x-ms-client-tenant-id` header matches `AZURE_AD_TENANT_ID`
2. **Headers Present**: Both `x-ms-client-principal-id` and `x-ms-client-tenant-id` exist
3. **Header Source**: Headers can only be set by Azure API Management (not spoofable)

**Why MCS Uses Headers:**
- MCS authenticates users upfront with OAuth
- For A2A service-to-service calls, MCS propagates identity through headers
- This is Microsoft's platform design for API Management-proxied calls
- Equivalent security to OAuth (headers set by trusted infrastructure)

### Authentication Decision Tree

```mermaid
flowchart TD
    Start[Request Received] --> Health{Path = /health?}
    Health -->|Yes| Allow[✓ Allow<br/>No auth required]
    Health -->|No| CheckMode{AUTH_MODE?}

    CheckMode -->|no-auth| Allow
    CheckMode -->|microsoft| CheckAuth{Authentication<br/>Method?}

    CheckAuth --> OAuth{Authorization<br/>Header Present?}
    OAuth -->|Yes| ExtractJWT[Extract JWT Token]
    ExtractJWT --> ValidateJWT{Validate JWT}
    ValidateJWT -->|Valid Signature<br/>Valid Audience<br/>Valid Issuer<br/>Not Expired| OAuthSuccess[✓ Authenticated<br/>via OAuth]
    ValidateJWT -->|Invalid| Reject401[✗ 401 Unauthorized]

    OAuth -->|No| CheckMCS{MCS Headers<br/>Present?}
    CheckMCS -->|Yes| ExtractHeaders[Extract<br/>principal-id<br/>tenant-id]
    ExtractHeaders --> ValidateTenant{Tenant<br/>Matches?}
    ValidateTenant -->|Yes| MCSSuccess[✓ Authenticated<br/>via MCS Headers]
    ValidateTenant -->|No| Reject401

    CheckMCS -->|No| Reject401

    OAuthSuccess --> Process[Process Request]
    MCSSuccess --> Process
    Allow --> Process
```

### Authentication Summary

| Aspect | OAuth 2.0 JWT | MCS Headers |
|--------|---------------|-------------|
| **When Used** | Direct API calls, testing | MCS A2A calls through APIM |
| **How Sent** | `Authorization: Bearer <token>` | `x-ms-client-principal-id`, `x-ms-client-tenant-id` |
| **What Validated** | JWT signature, audience, issuer, expiration | Tenant ID match |
| **User Identity** | From JWT claims (name, email, oid) | From headers (principal-id, agent-name) |
| **Security** | Cryptographic signature verification | Headers set by trusted infrastructure |
| **Expires** | Yes (typically 1 hour) | No (per-request identity) |

**Both methods:**
- Provide equivalent security for their use cases
- Extract user identity for audit logging
- Validate requests are from your tenant
- Are handled automatically by the agent

## User Identity Extraction

### From OAuth JWT Tokens

The agent extracts these claims from Azure AD JWT tokens:

| Claim | Purpose | Required |
|-------|---------|----------|
| `name` | User's display name (preferred) | No |
| `preferred_username` | Fallback username (usually email) | No |
| `email` | User's email address | No |
| `oid` | Object ID (unique user identifier) | Yes |
| `aud` | Audience (must match client ID) | Yes (validated) |
| `iss` | Issuer (must match Azure AD issuer) | Yes (validated) |
| `exp` | Expiration timestamp | Yes (validated) |
| `tid` | Tenant ID | Yes (validated) |

**Example JWT Claims:**
```json
{
  "aud": "1e5ee70f-eb2f-42c7-ab71-3874b43a02ca",
  "iss": "https://login.microsoftonline.com/efb073bb-283b-4757-a252-22af963721bc/v2.0",
  "iat": 1768412605,
  "exp": 1768416505,
  "name": "Roel Schenk",
  "email": "roel.schenk@company.com",
  "oid": "6173da01-d84e-4dbd-beef-12fadce152f1",
  "tid": "efb073bb-283b-4757-a252-22af963721bc"
}
```

### From MCS Headers

The agent extracts user identity from these request headers:

| Header | Purpose | Required |
|--------|---------|----------|
| `x-ms-client-principal-id` | User's object ID in Azure AD | Yes |
| `x-ms-client-tenant-id` | User's tenant ID | Yes (validated) |
| `x-ms-client-object-id` | User's object ID (alternate) | No |
| `x-ms-entra-agent-name` | Agent/user display name | No |

**Example Headers:**
```
x-ms-client-principal-id: 6173da01-d84e-4dbd-beef-12fadce152f1
x-ms-client-tenant-id: efb073bb-283b-4757-a252-22af963721bc
x-ms-entra-agent-name: copilots_header_crf88_rrs_a2a_test
```

**Agent Logs:**
- OAuth: `Successfully authenticated via JWT: Roel Schenk (roel.schenk@company.com)`
- MCS: `Authenticated via MCS headers: copilots_header_crf88_rrs_a2a_test (principal: 6173da01-d84e-4dbd-beef-12fadce152f1)`

## Security Considerations

### General Security

1. **HTTPS Required**: Always use HTTPS in production to protect credentials
   - JWT tokens can be intercepted over HTTP
   - HTTPS also protects MCS headers from tampering in transit

2. **Tenant Isolation**: Both authentication methods validate tenant ID
   - OAuth: Validated through JWT issuer claim
   - MCS: Validated through `x-ms-client-tenant-id` header
   - Only requests from your tenant are accepted

3. **No Credential Storage**: Agent doesn't store tokens or credentials
   - OAuth tokens validated and discarded per-request
   - MCS headers extracted per-request
   - No session state maintained

### OAuth-Specific Security

4. **Token Expiration**: Azure AD tokens expire (typically 1 hour)
   - Clients must refresh tokens automatically
   - Prevents long-lived credential theft
   - Agent validates `exp` claim on every request

5. **JWKS Caching**: Agent caches Azure AD public keys for signature validation
   - Keys fetched from `https://login.microsoftonline.com/{tenant-id}/discovery/v2.0/keys`
   - Cache reduces latency and Azure AD load
   - Keys automatically refreshed when they rotate

6. **Cryptographic Validation**: Full JWT validation on every request
   - Signature verified using Azure AD public keys (RS256)
   - Audience claim must match configured audience(s)
   - Issuer claim must match configured issuer(s)
   - Prevents token forgery and replay attacks

### MCS Header Security

7. **Infrastructure-Only Headers**: MCS headers can only be set by Azure API Management
   - End users cannot spoof these headers
   - Headers added by trusted Microsoft infrastructure
   - Equivalent security to OAuth for MCS use case

8. **Tenant Validation**: MCS tenant ID must match configured tenant
   - Prevents cross-tenant requests
   - Header validated on every request
   - Failed validation returns 401 Unauthorized

### Production Best Practices

9. **Keep AUTH_MODE=microsoft in Production**: Even for MCS-only deployments
   - Provides defense in depth
   - Prevents accidental no-auth deployments
   - Enables audit logging of user identity

10. **Monitor Authentication Logs**: Enable audit logging for security monitoring
    ```bash
    LOG_LEVEL=INFO uv run agent.py
    ```
    - Logs successful authentications with user identity
    - Logs failed authentication attempts with reasons
    - Helps detect unauthorized access attempts

11. **Regular Security Updates**: Keep dependencies updated
    - Update `pyjwt` for security patches
    - Update `a2a-sdk` for protocol improvements
    - Monitor Azure AD security advisories

## Testing Your Authentication Setup

After configuring authentication, test both methods:

### Test 1: MCS Integration (Header Authentication)

1. Configure your Copilot Studio agent with the custom connector
2. Create an authenticated connection
3. Send a test message through the Copilot
4. **Check agent logs** for:
   ```
   Authenticated via MCS headers: copilots_header... (principal: ...)
   ```

**If you see 401 errors**, check:
- `AUTH_MODE=microsoft` is set in `.env`
- Tenant IDs match in Azure AD configuration
- Agent logs show what authentication method was attempted

### Test 2: OAuth with Azure CLI (JWT Authentication)

```bash
# Get token
TOKEN=$(az account get-access-token \
  --resource api://{YOUR-CLIENT-ID} \
  --query accessToken \
  --output tsv)

# Test request
curl -X POST https://your-agent-url/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":"1","method":"message/send","params":{"message":{"role":"user","parts":[{"kind":"text","text":"test"}],"messageId":"1"}}}'
```

**Check agent logs** for:
```
Successfully authenticated via JWT: Your Name (your.email@company.com)
```

### Test 3: Custom Connector Test (Power Platform)

1. Go to Power Platform → Custom Connectors
2. Open your connector → Test tab
3. Create a connection (authenticate)
4. Test the operation

**Expected**: Should succeed and show authenticated in connector test UI

## Quick Reference

### Important URLs

| Purpose | URL |
|---------|-----|
| Azure Portal | https://portal.azure.com/ |
| App Registrations | Azure AD → App registrations |
| Token Endpoint | `https://login.microsoftonline.com/{tenant-id}/oauth2/v2.0/token` |
| JWKS Keys | `https://login.microsoftonline.com/{tenant-id}/discovery/v2.0/keys` |

### Key Concepts

| Term | Description |
|------|-------------|
| **Application ID URI** | `api://{client-id}` - Your agent's unique API identifier |
| **Scope** | `api://{client-id}/access_as_user` - Permission clients request |
| **Audience (aud)** | Who the token is intended for (your client ID) |
| **Issuer (iss)** | Who issued the token (Azure AD for your tenant) |
| **Delegated Permission** | Client acts on behalf of a signed-in user |
| **Application Permission** | Client acts as itself (service-to-service) |

### Required Azure AD Values

```bash
# From Azure Portal → Your App → Overview
AZURE_AD_TENANT_ID=<Directory (tenant) ID>
AZURE_AD_CLIENT_ID=<Application (client) ID>

# Support multiple audiences (for OAuth + connector tests)
AZURE_AD_AUDIENCE=<Application (client) ID>,https://apihub.azure.com

# Support both v1.0 and v2.0 tokens
AZURE_AD_ISSUER=https://login.microsoftonline.com/<tenant-id>/v2.0,https://sts.windows.net/<tenant-id>/
```

### Authentication Method Summary

| Method | When Used | Authentication Header/Data |
|--------|-----------|---------------------------|
| **OAuth 2.0 JWT** | Azure CLI, Postman, direct calls, connector tests | `Authorization: Bearer <jwt>` |
| **MCS Headers** | Microsoft Copilot Studio A2A calls | `x-ms-client-principal-id`<br/>`x-ms-client-tenant-id` |

Both methods automatically supported when `AUTH_MODE=microsoft`.

### Client Token Request

**Delegated (on behalf of user):**
```
Scope: api://{your-agent-client-id}/access_as_user
```

**Application (service-to-service):**
```
Scope: api://{your-agent-client-id}/.default
```
