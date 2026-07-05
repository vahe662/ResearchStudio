# Etsy Research Studio Architecture

## Project Structure

```
EtsyResearchStudio/

database/
models/
providers/
parsers/
services/
controllers/
ui/
docs/
```

## Data Flow

```
GUI
    ↓
Controller
    ↓
Service
    ↓
Provider
    ↓
Parser
    ↓
Repository
    ↓
SQLite Database
```

## Responsibilities

### UI
Displays information and handles user interaction.

### Controllers
Coordinate application logic.

### Services
Perform business operations.

### Providers
Download data from Etsy or other sources.

### Parsers
Convert HTML into Python objects.

### Repository
Save and load data from SQLite.

### Models
Represent application data.