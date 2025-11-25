"""
FastAPI application for the powerplant production plan API.
"""

from fastapi import FastAPI, HTTPException, status
from fastapi.responses import JSONResponse
from typing import List
import logging

"""
    Models and Services
"""
from app.models import ProductionPlanRequest, PowerPlantProduction
from app.services import calculate_production_plan

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="Powerplant Production Plan API",
    description="API for calculating optimal power production plans based on merit order",
    version="1.0.0",
)


"""
    Health check endpoint
"""


@app.get("/", tags=["Health"])
async def root():
    """Health check endpoint."""
    return {"status": "ok", "message": "Powerplant Production Plan API is running"}


"""
    Production plan calculation endpoint"""


@app.post(
    "/productionplan",
    response_model=List[PowerPlantProduction],
    status_code=status.HTTP_200_OK,
    tags=["Production Plan"],
    summary="Calculate production plan",
    description="Calculate the optimal production plan for powerplants based on load demand and fuel costs",
)
async def calculate_production_plan_endpoint(request: ProductionPlanRequest):
    """
    Calculate the optimal production plan for the given load and powerplants.

    The algorithm uses merit order (sorting by cost) to determine which powerplants
    to activate and how much power each should produce.

    Args:
        request: Production plan request containing load, fuels and powerplants

    Returns:
        List of powerplant productions showing how much each plant should produce

    Raises:
        HTTPException: If calculation fails or constraints cannot be satisfied
    """
    try:
        logger.info(f"Received production plan request for load: {request.load} MWh")

        # Convert Pydantic models to dictionaries for the service
        fuels_dict = {
            "gas(euro/MWh)": request.fuels.gas_euro_mwh,
            "kerosine(euro/MWh)": request.fuels.kerosine_euro_mwh,
            "co2(euro/ton)": request.fuels.co2_euro_ton,
            "wind(%)": request.fuels.wind_percent,
        }

        powerplants_list = [
            {
                "name": plant.name,
                "type": plant.type,
                "efficiency": plant.efficiency,
                "pmin": plant.pmin,
                "pmax": plant.pmax,
            }
            for plant in request.powerplants
        ]

        # Calculate production plan
        result = calculate_production_plan(
            load=request.load, fuels=fuels_dict, powerplants=powerplants_list
        )

        # Validate total production matches load
        total_production = sum(plant["p"] for plant in result)
        if abs(total_production - request.load) > 0.1:
            logger.warning(
                f"Production plan does not exactly match load. "
                f"Production: {total_production}, Load: {request.load}"
            )

        logger.info(
            f"Successfully calculated production plan. Total production: {total_production} MWh"
        )

        return result

    except ValueError as e:
        logger.error(f"Validation error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid input: {str(e)}"
        )
    except Exception as e:
        logger.error(f"Error calculating production plan: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error calculating production plan: {str(e)}",
        )


"""
    Even though all exceptions are handled on endpoints, 
    it's good practice to have a global exception handler.
"""


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Global exception handler for unhandled errors."""
    logger.error(f"Unhandled exception: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Internal server error"},
    )
