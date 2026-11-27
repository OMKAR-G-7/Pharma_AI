# PharmAgent — Agentic AI Pharma System

An academic final-year B.Tech Artificial Intelligence and Data Science project demonstrating an agent-powered pharmacy management and ordering system.

## Overview

PharmAgent combines a conventional full-stack pharmacy application with an agentic AI assistant.

Customers can browse medicines and place orders manually or interact with an AI assistant using natural language.

The system integrates medicine identification, inventory verification, conversational cart management, prescription validation, secure payment confirmation, simulated order fulfillment, tracking and invoice generation.

## Key Features

### Customer Application

- Customer registration and authentication
- Medicine catalogue and search
- Shopping cart management
- Manual checkout
- Prescription submission
- Razorpay test-mode payments
- Order history and tracking
- Invoice generation
- Customer profile management

### Agentic AI Assistant

- Natural language medicine ordering
- Intent classification
- Medicine and quantity extraction
- Medicine strength and dosage-form clarification
- Inventory availability verification
- Conversational cart management
- Persistent conversation state
- Checkout validation
- Explicit payment confirmation
- Post-payment conversation resumption
- Order tracking
- Voice assistant integration

### Administration

- Administrative dashboard
- Inventory management
- Order management
- Financial reporting
- Prescription review workflow
- Pharmacist dashboard
- Automated order status progression
- Invoice and notification processing

## Agent Architecture

| Agent | Responsibility |
|---|---|
| Supervisor Agent | Coordinates conversational workflows |
| Chat Agent | Processes customer requests and conversation state |
| Inventory Agent | Checks medicine availability |
| Cart Agent | Manages conversational cart operations |
| Prescription Agent | Supports prescription verification workflows |
| Safety Agent | Supports safety checks |
| Order Tracking Agent | Retrieves customer order information |
| Order Management Agent | Coordinates simulated order progression |
| Invoice Agent | Supports invoice generation |
| Notification Agent | Handles notification workflows |

## System Architecture

```mermaid
flowchart TD
    A[Customer] --> B[Web Application]
    B --> C[Manual Shopping]
    B --> D[Chat or Voice Assistant]

    D --> E[Supervisor Agent]
    E --> F[Chat Agent]
    F --> G[Medicine Identification]
    G --> H[Inventory Verification]
    H --> I[Cart Agent]

    C --> I

    I --> J[Checkout Validation]
    J --> K[Prescription Verification]
    K --> L[Customer Payment Confirmation]
    L --> M[Razorpay Test Payment]

    M --> N[Order Fulfillment]
    N --> O[Order Management Agent]
    O --> P[Order Tracking]
    O --> Q[Invoice Generation]
    O --> R[Notification Processing]

    S[(SQLite Database)]
    I --> S
    J --> S
    N --> S
```

## Technology Stack

| Layer | Technology |
|---|---|
| Backend | Python, FastAPI |
| Frontend | HTML, CSS, JavaScript, Jinja2 |
| Database | SQLite |
| AI Orchestration | LangGraph, LangChain |
| Local Language Model | Ollama, Llama 3.2 |
| Embeddings | Sentence Transformers |
| Vector Database | ChromaDB |
| Speech Recognition | Faster Whisper, PyAV |
| Payment Gateway | Razorpay Test Mode |
| Authentication | Session-based authentication, Argon2 |
| PDF Invoices | ReportLab |
| Notifications | SMTP and background workers |

## Project Structure

```text
PharmAgent/
├── app/
│   ├── agents/
│   ├── database/
│   ├── migrations/
│   ├── schemas/
│   ├── services/
│   ├── static/
│   ├── templates/
│   ├── tests/
│   ├── workers/
│   ├── config.py
│   └── main.py
├── data/
│   └── demo/
│       └── medicines.csv
├── scripts/
│   └── setup_demo.py
├── .env.example
├── .gitignore
├── requirements.txt
├── requirements-lock.txt
└── README.md
```

## Installation

### 1. Prerequisites

- Python
- Git
- Ollama
- Internet access for initial dependency and model downloads
- Razorpay test-mode account credentials

The development environment used Python 3.14.7 on Windows.

### 2. Create a virtual environment

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements-lock.txt
```

The lock file records the development environment. Compatibility with other operating systems and Python versions has not been established.

### 4. Prepare Ollama

```powershell
ollama pull llama3.2
```

Ensure Ollama is running before using the AI assistant.

### 5. Configure environment variables

```powershell
Copy-Item .env.example .env
```

Configure the following values in `.env`:

```dotenv
SESSION_SECRET=
RAZORPAY_KEY_ID=
RAZORPAY_KEY_SECRET=

INVENTORY_MODE=DEMO
ORDER_MANAGEMENT_MODE=AUTOMATIC_DEMO
ORDER_STAGE_INTERVAL=30

NOTIFICATION_ENABLED=false
NOTIFICATION_MODE=TEST
```

Generate a unique session secret of at least 32 characters.

Use only valid Razorpay test-mode credentials.

Never commit or share the populated `.env` file.

### 6. Initialize the demonstration database

```powershell
python -m scripts.setup_demo
```

The setup script:

- Initializes the base database.
- Executes 13 database migrations.
- Creates and verifies 27 required application tables.
- Imports 100 synthetic catalogue products.
- Creates one fictional checkout-enabled test product.
- Checks database integrity and foreign-key consistency.
- Prevents accidental overwriting of existing databases.

The setup script is intended for fresh installations only.

### 7. Create an administrator

```powershell
python -m app.create_admin
```

Follow the interactive instructions.

### 8. Start the application

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open the application at:

```text
http://127.0.0.1:8000
```

FastAPI documentation:

```text
http://127.0.0.1:8000/docs
```

## Demonstration Workflow

Register a customer account and open the AI assistant.

Example request:

```text
I want 2 Testamine 100 mg tablets.
```

Follow the assistant's clarification and confirmation prompts.

The assistant can identify the fictional product, check inventory, add it to the cart, validate checkout and request payment confirmation.

Complete payment using the secure Razorpay test checkout interface.

After successful payment, the demonstration system supports simulated order progression, order tracking and invoice generation.

Testamine is a fictional product created exclusively for software testing. It is not a real medicine.

## Automated Order Workflow

```text
Payment Verification
        |
        v
Fulfillment Validation
        |
        v
Processing
        |
        v
Packed
        |
        v
Dispatched
        |
        v
Delivered
        |
        v
Completed
```

Automatic progression is restricted to the demonstration environment and simulated inventory.

## Background Workers

- Fulfillment worker
- Order management worker
- Invoice worker
- Notification worker
- Refund worker

## Safety and Security

The application includes safeguards for:

- Unknown and ambiguous medicine identification
- Incorrect medicine strength and dosage form
- Unverified prescription policies
- Customer ownership of carts and orders
- Explicit payment authorization
- Confirmation expiration
- Changed-cart detection
- Duplicate cart operations
- Duplicate captured payments
- Payment reconciliation
- Prescription quantity usage
- Database overwrite prevention

These safeguards are demonstration implementations and do not constitute clinical, regulatory or production security certification.

## Regression Testing

Run the verified standalone regression modules:

```powershell
python -m app.tests.test_medicine_matching_safety
python -m app.tests.test_agent_payment_confirmation
python -m app.tests.test_chat_payment_action
python -m app.tests.test_confirmation_expiry
```

| Test Suite | Passed |
|---|---:|
| Medicine matching safety | 10 |
| Agent payment confirmation | 18 |
| Chat payment action | 4 |
| Confirmation expiry | 15 |
| Total | 47 |

All 47 selected regression checks passed in an isolated fresh-database verification environment.

Additional test modules are included in the repository. Some require specific fixtures or external services and should be reviewed before execution.

## Verification Results

| Verification | Result |
|---|---|
| Database migrations | 13/13 passed |
| Required application tables | 27/27 verified |
| Demonstration products | 101 |
| SQLite integrity check | Passed |
| Foreign-key violations | 0 |
| Database overwrite protection | Passed |
| Selected regression checks | 47/47 passed |
| Python syntax compilation | Passed |

Manual and agentic ordering, test payment processing, simulated fulfillment and invoice generation were also exercised in an earlier isolated demonstration environment.

## Privacy and Repository Safety

The repository excludes private runtime data, including:

- Environment credentials
- Customer databases
- Conversation databases
- Uploaded prescriptions
- Generated invoices
- Database backups
- Local model files
- Regulatory vector databases
- Virtual environments

Only synthetic demonstration catalogue data is included.

## Known Limitations

- The catalogue contains synthetic demonstration data.
- Inventory quantities and delivery progression are simulated.
- Real payment processing is not supported.
- Payment requires explicit customer authorization.
- Voice end-to-end verification remains pending.
- Speech recognition requires locally provisioned model files.
- Regulatory evidence must be provisioned separately.
- Clean dependency installation in a new virtual environment remains unverified.
- Browser checkout in the final fresh installation remains unverified.
- The selected regression tests do not cover every application feature.
- The application is not intended for production pharmacy operations.

## Future Scope

- Comprehensive multilingual voice testing
- Improved regulatory evidence retrieval
- Integration with verified pharmacy inventory systems
- Expanded automated test coverage
- Production-grade deployment and security hardening
- Clinically and legally validated prescription workflows

## Disclaimer

PharmAgent is an academic software engineering and agentic AI demonstration.

It is not a licensed pharmacy, medical diagnostic system or substitute for a qualified healthcare professional.

All demonstration inventory, prices, payments and fulfillment operations must be treated as simulated.
