# Powerplant Production Plan API - Implementation

This is a FastAPI implementation of the powerplant production plan challenge for ENGIE GEM SPaaS team.

## Overview

The API calculates the optimal power production plan for multiple powerplants based on:

- Total load demand (MWh)
- Fuel costs (gas, kerosine, CO2 emissions)
- Wind availability
- Powerplant characteristics (efficiency, pmin, pmax)

The algorithm uses **merit order** (sorting powerplants by production cost) to determine which plants to activate and how much power each should produce.

## Project Structure

```
powerplant-coding-challenge/
├── app/
│   ├── __init__.py
│   ├── main.py                 # FastAPI application and endpoints
│   ├── models.py               # Pydantic models for request/response validation
│   └── services/
│       ├── __init__.py
│       └── production_plan_service.py  # Production plan calculation logic
├── example_payloads/           # Example request/response files
├── requirements.txt            # Python dependencies
└── IMPLEMENTATION_README.md    # This file
```

## Requirements

- Python 3.8 or higher
- pip (Python package installer)

## Installation

1. **Create a virtual environment** (recommended):

   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

2. **Install dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```

## Running the Application

You can run the API server on port 8888 using either Docker or directly with Uvicorn:

### Option 1: Run with Docker

1. **Build the Docker image** (from the project root):

```powershell
docker build -t powerplant-api .
```

2. **Run the container**:

```powershell
docker run -p 8888:8888 powerplant-api
```

The API will be available at: `http://localhost:8888`

### Option 2: Run locally with Uvicorn

```powershell
uvicorn app.main:app --host 0.0.0.0 --port 8888 --reload
```

The API will be available at: `http://localhost:8888`

## API Documentation

Once the server is running, you can access:

- **Interactive API documentation (Swagger UI)**: http://localhost:8888/docs
- **OpenAPI schema**: http://localhost:8888/openapi.json

## API Endpoints

### POST /productionplan

Calculate the optimal production plan for powerplants.

**Request Body**:

```json
{
  "load": 910,
  "fuels": {
    "gas(euro/MWh)": 13.4,
    "kerosine(euro/MWh)": 50.8,
    "co2(euro/ton)": 20,
    "wind(%)": 60
  },
  "powerplants": [
    {
      "name": "gasfiredbig1",
      "type": "gasfired",
      "efficiency": 0.53,
      "pmin": 100,
      "pmax": 460
    }
  ]
}
```

**Response**:

```json
[
  {
    "name": "windpark1",
    "p": 90.0
  },
  {
    "name": "gasfiredbig1",
    "p": 460.0
  }
]
```

## Testing the API

### Testing with pytest

To run all automated tests for the API, use the following command from the project root:

```powershell
pytest tests/test_api.py -v
```

This will execute all test cases and display detailed output. Ensure your virtual environment is activated and dependencies are installed before running the tests.

## Algorithm Description

The production plan calculation follows these steps:

1. **Calculate cost per MWh** for each powerplant:

   - **Wind turbines**: 0 €/MWh (zero fuel cost)
   - **Gas-fired**: `(gas_price / efficiency) + (0.3 * co2_price)`
   - **Turbojet**: `kerosine_price / efficiency`

2. **Apply wind factor**: Adjust wind turbine `pmax` by wind percentage

3. **Sort by merit order**: Order plants by cost (cheapest first)

4. **Allocate power**:

   - Start with cheapest plants
   - Respect `pmin` (minimum power) and `pmax` (maximum power) constraints
   - Ensure total production equals load demand

5. **Round to 0.1 MW**: All power values are multiples of 0.1 MW

## Features Implemented

✅ REST API with `/productionplan` POST endpoint  
✅ Pydantic models for request/response validation  
✅ Merit order algorithm (cost-based optimization)  
✅ CO2 emission cost calculation (0.3 ton/MWh for gas-fired plants)  
✅ Wind turbine power adjustment based on wind percentage  
✅ pmin/pmax constraint handling  
✅ Power rounding to 0.1 MW precision  
✅ Comprehensive logging  
✅ Error handling and validation  
✅ API documentation (Swagger/ReDoc)  
✅ Structured project with separation of concerns

## Good Practices Implemented

- **Separation of concerns**: Models, services, and API endpoints in separate files
- **Type hints**: Full typing for better code maintainability
- **Pydantic validation**: Automatic request/response validation
- **Logging**: Comprehensive logging for debugging and monitoring
- **Error handling**: Proper HTTP status codes and error messages
- **Documentation**: API auto-documentation with FastAPI
- **Code organization**: Clear package structure

## Notes

- The algorithm prioritizes plants by cost and capacity
- CO2 emissions are factored into gas-fired plant costs (0.3 ton CO2 per MWh)
- Wind turbines always have priority due to zero cost
- The solution handles edge cases with `pmin` constraints

## Future Improvements

- Add unit tests
- Implement more sophisticated constraint handling
- Add Docker support
- Add configuration management
- Implement caching for repeated calculations
- Add metrics and monitoring endpoints
