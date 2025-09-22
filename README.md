# NDIS MCP Server

![Python](https://img.shields.io/badge/python-v3.8+-blue.svg)
![PostgreSQL](https://img.shields.io/badge/postgresql-12+-316192.svg)
![FastAPI](https://img.shields.io/badge/FastAPI-005571?logo=fastapi)
![AI](https://img.shields.io/badge/AI-Claude-brightgreen)
![MCP](https://img.shields.io/badge/MCP-Server-orange)
![Multi-Tenant](https://img.shields.io/badge/Multi--Tenant-Architecture-purple)

A specialized Model Context Protocol (MCP) server designed for NDIS service providers to access their operational data through AI-powered conversations. Built with FastMCP framework, this server enables natural language queries against comprehensive NDIS databases, supporting everything from daily roster management to participant care coordination through secure, multi-tenant architecture.

## Project Overview

This MCP server bridges the gap between NDIS service providers and their data through intelligent conversation. Rather than wrestling with complex database queries or navigating multiple screens to find information, care coordinators, managers, and support workers can simply ask questions like "Who's working today?" or "Show me John's medication schedule" and get immediate, accurate answers.

The server connects to your existing NDIS database and understands the unique terminology and relationships within disability services - from participant care plans to staff rosters, from incident reports to funding utilization.

## SaaS Multi-Tenant Architecture

### Database Architecture
Our multi-tenant design ensures complete data separation between NDIS service providers while sharing infrastructure costs:

- **Tenant Isolation**: Each service provider operates in their own database schema (like having separate filing cabinets)
- **Automatic Security**: Row Level Security prevents any cross-contamination of data between organizations
- **Shared Platform**: Multiple service providers can use the same system without seeing each other's information
- **Conversation Tracking**: Built-in AI conversation management to track how staff interact with data

### What It Manages
The system understands and tracks all aspects of NDIS service delivery:

- **Participants**: Your NDIS clients with their unique needs, preferences, and goals
- **Staff Management**: Support workers, coordinators, and their qualifications and schedules
- **Service Delivery**: From daily rosters to group activities, transport arrangements to recurring services
- **Health & Safety**: Medication administration, incident reporting, risk assessments
- **Business Operations**: Referral management, invoicing, funding tracking, and compliance documentation
- **Properties & Vehicles**: SIL accommodation management and fleet tracking
- **AI Conversations**: Track how staff interact with the system and what information they need

## Features

- **FastMCP Framework**: Built with FastMCP for superior performance and developer experience
- **Secure Database Access**: Read-only SQL query execution with comprehensive safety validation
- **Multi-Tenant Architecture**: Complete tenant isolation with Row Level Security (RLS)
- **NDIS Domain Expertise**: Purpose-built for disability service provider operations
- **Claude Desktop Integration**: Ready for use with Claude Desktop application
- **Comprehensive Logging**: Detailed execution tracking and audit trails
- **High Performance**: Optimized for speed and efficiency with FastMCP's streamlined architecture

## What is FastMCP?

FastMCP is a high-performance, developer-friendly framework for building Model Context Protocol (MCP) servers. It provides:

- **Simplified API**: Clean decorator-based tool definitions
- **Better Performance**: Optimized protocol handling and reduced overhead  
- **Developer Experience**: Enhanced debugging, better error messages, and streamlined development
- **Full MCP Compliance**: 100% compatible with Claude Desktop and all MCP clients

## Installation

### Prerequisites

- Python 3.8 or higher
- PostgreSQL 12 or higher installed locally
- Claude Desktop application (for integration)

### Quick Start - Get Running in 5 Minutes! 🚀

**Don't worry about cloud databases or complex setups** - this project comes with everything you need to test locally.

#### Step 1: Set Up Your Local Database

First, make sure PostgreSQL is running on your machine, then:

```bash
# Create a fresh database for testing
createdb ndis_test_database

# Set up the complete schema (creates all tables, relationships, and security)
psql -d ndis_test_database -f database/schema.sql
```

#### Step 2: Fill It With Realistic Test Data

```bash
# Navigate to the synthetic data generator
cd "database/synthetic seeder"

# Install the data generator dependencies
pip install -r requirements.txt

# Generate test data (creates 3 test organizations with realistic participants, staff, and services)
python generate_synthetic.py --tenants 3 --participants 50 --employees 20
```

This creates test data for 3 different NDIS service providers, each with:
- 50 participants with realistic care plans
- 20 staff members with proper qualifications
- Hundreds of realistic service records, rosters, and interactions
- Sample incidents, medications, and documentation

#### Step 3: Install and Configure the MCP Server

```bash
# Install Python dependencies
pip install -r requirements.txt

# Install the package in development mode
pip install -e .
```

#### Step 4: Configure Your Environment

Create a `.env` file with your local database details:

```env
# Use your local database (replace 'your_username' with your PostgreSQL username)
DATABASE_URL=postgresql://your_username:your_password@localhost:5432/ndis_test_database
MCP_SERVER_NAME=ndis-mcp-server
LOG_LEVEL=INFO
```

**That's it!** You now have a fully functional NDIS database with realistic test data to explore.

#### What's In Your Test Database?

The synthetic data generator creates a realistic NDIS environment with:

**Organizations**: 3 different service providers (e.g., "Sunshine Support Services", "Community Care Plus")

**People**: 
- 50 participants with diverse needs (autism, intellectual disability, physical disability, etc.)
- 20 staff members (support workers, coordinators, managers) with realistic qualifications
- Emergency contacts, family members, and support networks

**Services & Operations**:
- Daily rosters with realistic shift patterns
- Service delivery records across multiple categories (personal care, community access, transport)
- Medication schedules and administration records
- Incident reports with proper classifications and follow-ups

**Business Data**:
- Care plans with NDIS goals and outcomes
- Financial records and funding allocations
- Vehicle fleet management
- Training records and compliance tracking

#### Quick Test - Is Everything Working?

```bash
# Test your database connection
psql -d ndis_test_database -c "SELECT COUNT(*) as participants FROM tenant_001.participants;"

# You should see something like: participants | 50
```

#### Having Issues?

**"Command not found: createdb"** - PostgreSQL isn't in your PATH. Try the full path or use pgAdmin instead.

**"Permission denied"** - Make sure PostgreSQL is running and you have the right username/password.

**"No such file"** - Make sure you're in the mcp_server directory when running the schema command.

## Usage

### Standalone Mode

```bash
# Run the MCP server directly
python -m ndis_mcp_server.server

# Or use the installed script
ndis-mcp-server
```

### Claude Desktop Integration

1. **Add to Claude Desktop Configuration**:
   
   Edit your Claude Desktop configuration file:
   - Windows: `%APPDATA%\Claude\claude_desktop_config.json`
   - macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`

2. **Configuration Example**:

```json
{
  "mcpServers": {
    "ndis-database-fastmcp": {
      "command": "python",
      "args": ["-m", "ndis_mcp_server.server"],
      "env": {
        "DATABASE_URL": "postgresql://your_username:your_password@localhost:5432/ndis_test_database",
        "LOG_LEVEL": "INFO",
        "MCP_SERVER_NAME": "ndis-fastmcp-server"
      }
    }
  }
}
```

3. **Restart Claude Desktop** to load the new MCP server.

#### Ready to Explore Your Test Data!

Once connected, you can immediately start exploring your realistic test database. Try asking Claude:

**"Show me all the participants"** - See the 50 test participants with their realistic names and conditions

**"Who's working today?"** - View current roster assignments (note: the synthetic data includes schedules around the current date)

**"List the different service providers"** - See your 3 test organizations (tenant_001, tenant_002, tenant_003)

**"Show me some medication schedules"** - Explore the realistic medication management data

The beauty is that every query works on completely isolated, realistic test data - perfect for learning the system without any privacy concerns!

## What You Can Ask

The beauty of this system is that you don't need to know SQL or database structure. Just ask questions in plain English:

### Daily Operations
- "Who's working today and what services are they providing?"
- "Show me all cancelled services this week and why they were cancelled"
- "Which participants need medication administration today?"
- "Are there any incidents that need follow-up?"

### Participant Management  
- "List all active participants and their primary support workers"
- "Show me John Smith's current medications and dosages"
- "What are the upcoming goals review dates?"
- "Which participants have funding that expires soon?"

### Business Intelligence
- "How many service hours did we deliver last month by service type?"
- "What's our average response time to new referrals?"
- "Show me staff utilization rates for the past quarter"
- "Which vehicles are due for maintenance?"

### Compliance & Quality
- "List all reportable incidents from the last 30 days"
- "Show me training compliance status for all staff"
- "Which documents are expiring in the next 60 days?"
- "What's our average participant satisfaction rating?"

### How It Works Behind the Scenes

When you ask "Show me today's roster", the server:
1. Understands you want roster information for the current date
2. Generates the appropriate SQL query with proper joins
3. Applies security filters for your tenant
4. Returns formatted results you can easily read
5. Logs the interaction for audit purposes

## Development

### Running Tests

```bash
# Install development dependencies
pip install -e .[dev]

# Run tests
pytest

# Run with coverage
pytest --cov=ndis_mcp_server
```

### Code Quality

```bash
# Format code
black src/ tests/
isort src/ tests/

# Lint code
ruff check src/ tests/

# Type checking
mypy src/
```

## Architecture

### Project Structure
```
mcp_server/
├── src/ndis_mcp_server/
│   ├── __init__.py
│   ├── server.py          # Main FastMCP server implementation with tools
│   ├── database.py        # Multi-tenant database connection manager
│   ├── config.py          # Environment configuration management
│   ├── security.py        # Multi-tenant security and SQL validation
│   └── schema_context.py  # NDIS business domain context provider
├── tests/
│   ├── test_server_basic.py
│   └── test_fastmcp_server.py
├── pyproject.toml         # Package configuration with FastMCP
├── requirements.txt       # Runtime dependencies
├── claude_desktop_config.json  # Claude Desktop integration example
├── Makefile              # Development automation
└── README.md
```

### Multi-Tenant Database Schema
```
PostgreSQL Database:
├── public/                # Shared tables (users, system config)
├── tenant_001/           # Service Provider 1 schema
│   ├── participants      # NDIS clients
│   ├── employees         # Support workers & staff
│   ├── rosters          # Service schedules
│   ├── care_plans       # Individual support plans
│   ├── medications      # Medication management
│   ├── incidents        # Incident reports
│   └── ...              # Additional NDIS entities
├── tenant_002/           # Service Provider 2 schema
└── ...                   # Additional tenant schemas
```

### Key Components

#### FastMCP Server (`server.py`)
- **Tools Registration**: Decorators for MCP tool definitions
- **Database Integration**: Async database operations with connection pooling
- **Security Layer**: Multi-tenant validation and query sanitization
- **Schema Context**: NDIS business domain knowledge injection

#### Multi-Tenant Database Manager (`database.py`)
- **Connection Pooling**: AsyncPG connection pool management
- **Tenant Context**: Automatic tenant isolation enforcement
- **Query Execution**: Safe read-only query execution with validation
- **Result Formatting**: JSON serialization of PostgreSQL data types

#### Security Framework (`security.py`)
- **SQL Validation**: Prevention of dangerous operations and injection
- **Tenant Validation**: Schema-based tenant ID verification
- **Rate Limiting**: Per-tenant query frequency controls
- **Audit Logging**: Comprehensive query execution tracking

## SaaS Integration Capabilities

This MCP server is designed for seamless integration with SaaS NDIS Service Provider Software:

### Backend Integration
- **FastAPI Compatibility**: Can be imported and used alongside existing FastAPI backends
- **Async Operations**: Full async/await support for high-performance operations
- **Database Sharing**: Uses the same PostgreSQL database as your main application
- **Configuration Sync**: Shares environment configuration with existing systems

### Multi-Tenant Support
- **Schema Isolation**: Each NDIS service provider operates in isolation
- **Tenant Context**: Automatic tenant detection and validation
- **Cross-Tenant Prevention**: Impossible to access data from other service providers
- **Scalable Architecture**: Supports unlimited number of tenant organizations

### AI-Powered Querying
- **Natural Language**: Users can ask questions in plain English about their NDIS data
- **Business Context**: Built-in knowledge of NDIS terminology and relationships
- **Query Generation**: Automatic conversion of user requests to SQL queries
- **Domain Expertise**: Purpose-built for disability service provider operations

## Use Cases

### For NDIS Service Providers
- **Daily Operations**: "Show me today's roster for all support workers"
- **Participant Management**: "List all active participants and their support coordinators"
- **Service Tracking**: "How many hours of community access were delivered this month?"
- **Compliance Monitoring**: "Show me all incident reports from the last week"
- **Medication Management**: "Which participants require medication administration today?"
- **Staff Scheduling**: "Who is working this weekend and what services are they providing?"

### For Service Coordinators
- **Participant Reviews**: "Show me John Smith's care plan goals and progress"
- **Service Analytics**: "What are the most common service types we deliver?"
- **Quality Assurance**: "List all feedback ratings below 4 stars this month"
- **Resource Planning**: "How many new participants have we onboarded this quarter?"

### For Management & Reporting
- **Business Intelligence**: "Compare service delivery hours across different service types"
- **Financial Tracking**: "Show me budget utilization for each funding category"
- **Performance Metrics**: "What's our service completion rate by staff member?"
- **Compliance Reporting**: "Generate a summary of all safety incidents and their outcomes"

## Getting Started Quickly

### For IT Administrators
1. **Database Connection**: Point the server to your existing NDIS PostgreSQL database
2. **Security Setup**: Configure tenant isolation and user permissions
3. **Claude Integration**: Add the server to your Claude Desktop configuration
4. **User Training**: Show staff how to ask questions naturally

### For NDIS Managers
1. **Start Simple**: Begin with basic questions like "Who's working today?"
2. **Explore Gradually**: Try different types of queries to understand capabilities
3. **Share Examples**: Help your team learn by sharing useful question patterns
4. **Monitor Usage**: Review conversation logs to see how the system is being used

### Common Getting Started Issues

**"The server doesn't understand my question"**
- Try being more specific: "Show me John's medications" instead of "medications"
- Use NDIS terminology: "rosters" instead of "schedules"
- Include time frames: "today", "this week", "last month"

**"I'm getting too much data back"**
- Add filters: "active participants only" or "this month's services"
- Ask for summaries: "How many..." instead of "List all..."
- Use follow-up questions to narrow down results

**"The data looks wrong"**
- Remember this is live data from your operational database
- Check if you're looking at the right time period
- Verify you have the correct tenant context

### Logging

Enable comprehensive debug logging:

```bash
# Windows
set LOG_LEVEL=DEBUG
set ENABLE_QUERY_LOGGING=true

# Linux/macOS
export LOG_LEVEL=DEBUG
export ENABLE_QUERY_LOGGING=true

# Run the server
ndis-mcp-server
```

### Health Check

Verify server health and database connectivity:

```bash
# Quick server verification
python -c "from ndis_mcp_server.server import app; print(f'Server: {app.name} v{app.version}')"

# Database connectivity test
python -c "from ndis_mcp_server.database import db_manager; import asyncio; print(asyncio.run(db_manager.health_check()))"
```

## Performance Considerations

### Database Optimization
- **Indexing**: Ensure proper indexes on frequently queried columns (participant_id, employee_id, service_date)
- **Query Limits**: Use LIMIT clauses for exploratory queries to prevent large result sets
- **Date Ranges**: Limit date ranges for historical queries to improve performance
- **Connection Pooling**: The server uses connection pooling to optimize database connections

### Scaling for SaaS
- **Tenant Isolation**: Each tenant operates independently, allowing horizontal scaling
- **Resource Monitoring**: Monitor query complexity and execution times per tenant
- **Rate Limiting**: Built-in rate limiting prevents abuse and ensures fair resource usage
- **Caching Strategies**: Consider implementing query result caching for frequently accessed data


## Next Steps

### Extending the System
This MCP server is designed to grow with your organization:

- **Custom Queries**: Add new query patterns for your specific workflows
- **Integration**: Connect with other NDIS software systems
- **Analytics**: Build custom dashboards using conversation data
- **Training**: Develop team-specific question libraries

### Privacy and Compliance
- **Data Security**: All interactions are logged but data never leaves your environment
- **Audit Trail**: Complete history of who asked what and when
- **Role-Based Access**: Can be configured to limit access based on user roles
- **NDIS Compliance**: Designed with NDIS Privacy and Data Management requirements in mind

## Contributing

This MCP server is built for the NDIS community. We welcome contributions that make it more useful for disability service providers:

1. **Query Patterns**: Share common questions and their optimal query structures
2. **Business Rules**: Help encode more NDIS-specific logic and relationships
3. **Integration Examples**: Document how to connect with other NDIS systems
4. **User Training**: Contribute documentation for different user roles