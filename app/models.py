"""
Pydantic models for the powerplant production plan API.
"""

from typing import List, Literal
from pydantic import BaseModel, RootModel, Field, field_validator


"""
    Fuel costs and wind percentage
"""


class Fuels(BaseModel):
    gas_euro_mwh: float = Field(
        ..., alias="gas(euro/MWh)", description="Gas price in euro/MWh"
    )
    kerosine_euro_mwh: float = Field(
        ..., alias="kerosine(euro/MWh)", description="Kerosine price in euro/MWh"
    )
    co2_euro_ton: float = Field(
        ...,
        alias="co2(euro/ton)",
        description="CO2 emission allowance price in euro/ton",
    )
    wind_percent: float = Field(
        ..., alias="wind(%)", ge=0, le=100, description="Wind percentage"
    )

    model_config = {"populate_by_name": True}


"""
    Power plants 
"""


class PowerPlant(BaseModel):
    name: str = Field(..., description="Name of the powerplant")
    type: Literal["gasfired", "turbojet", "windturbine"] = Field(
        ..., description="Type of powerplant"
    )
    efficiency: float = Field(
        ..., ge=0, le=1, description="Efficiency of the powerplant"
    )
    pmin: float = Field(..., ge=0, description="Minimum power output in MW")
    pmax: float = Field(..., gt=0, description="Maximum power output in MW")

    @field_validator("pmax")
    @classmethod
    def validate_pmax_greater_than_pmin(cls, v, info):
        if "pmin" in info.data and v < info.data["pmin"]:
            raise ValueError("pmax must be greater than or equal to pmin")
        return v


"""
    Structure of the production plan request payload
"""


class ProductionPlanRequest(BaseModel):
    load: float = Field(..., gt=0, description="Total load demand in MWh")
    fuels: Fuels = Field(..., description="Fuel costs and wind information")
    powerplants: List[PowerPlant] = Field(
        ..., min_length=1, description="List of available powerplants"
    )


"""
    Power production of a single powerplant
"""


class PowerPlantProduction(BaseModel):

    name: str = Field(..., description="Name of the powerplant")
    p: float = Field(..., ge=0, description="Power produced in MW (multiple of 0.1)")

    @field_validator("p")
    @classmethod
    def validate_power_multiple(cls, v):
        """Validate that power is a multiple of 0.1 MW."""
        if round(v * 10) != v * 10:
            # Round to nearest 0.1 to handle floating point precision
            return round(v, 1)
        return v


# Type alias for the production plan response (list of PowerPlantProduction)
ProductionPlanResponse = RootModel[List[PowerPlantProduction]]
