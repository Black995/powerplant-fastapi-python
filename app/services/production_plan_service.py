"""
Service for calculating the production plan based on merit order.
"""

from typing import List, Dict
import logging

logger = logging.getLogger(__name__)


"""
    Helper class to manage powerplant data with calculated cost
"""


class PowerPlantWithCost:

    def __init__(
        self,
        name: str,
        type: str,
        efficiency: float,
        pmin: float,
        pmax: float,
        cost_per_mwh: float,
    ):
        self.name = name
        self.type = type
        self.efficiency = efficiency
        self.pmin = pmin
        self.pmax = pmax
        self.cost_per_mwh = cost_per_mwh
        self.power = 0.0


def calculate_cost_per_mwh(
    plant_type: str,
    efficiency: float,
    gas_price: float,
    kerosine_price: float,
    co2_price: float,
) -> float:
    """
    Calculate the cost per MWh for a powerplant.

    Args:
        plant_type: Type of powerplant (gasfired, turbojet, windturbine)
        efficiency: Efficiency of the powerplant
        gas_price: Price of gas in euro/MWh
        kerosine_price: Price of kerosine in euro/MWh
        co2_price: Price of CO2 emission allowances in euro/ton

    Returns:
        Cost per MWh of electricity produced
    """
    if plant_type == "windturbine":
        return 0.0
    elif plant_type == "gasfired":
        # Cost = (gas_price / efficiency) + CO2_cost
        # CO2 emissions: 0.3 ton per MWh
        fuel_cost = gas_price / efficiency
        co2_cost = 0.3 * co2_price
        return fuel_cost + co2_cost
    elif plant_type == "turbojet":
        # Turbojet uses kerosine / efficiency
        return kerosine_price / efficiency
    else:
        raise ValueError(f"Unknown plant type: {plant_type}")


def calculate_production_plan(
    load: float, fuels: Dict, powerplants: List[Dict]
) -> List[Dict[str, float]]:
    """
    Calculate the optimal production plan based on merit order.

    Algorithm:
    1. Calculate cost per MWh for each powerplant
    2. Sort powerplants by cost (merit order)
    3. Allocate power starting from cheapest plants
    4. Handle pmin constraints and adjust if needed
    5. Round all values to 0.1 MW precision

    Args:
        load: Total load demand in MWh
        fuels: Dictionary with fuel prices and wind percentage
        powerplants: List of powerplant dictionaries

    Returns:
        List of dictionaries with powerplant name and power production
    """
    logger.info(f"Calculating production plan for load: {load} MWh")
    logger.info(f"Power plants in initial state: {powerplants}")

    # Extract fuel prices
    gas_price = fuels.get("gas(euro/MWh)", 0)
    kerosine_price = fuels.get("kerosine(euro/MWh)", 0)
    co2_price = fuels.get("co2(euro/ton)", 0)
    wind_percent = fuels.get("wind(%)", 0) / 100.0

    # Create powerplant objects with costs
    plants_with_cost = []
    for plant in powerplants:
        cost = calculate_cost_per_mwh(
            plant["type"], plant["efficiency"], gas_price, kerosine_price, co2_price
        )

        # Adjust pmax for wind turbines based on wind percentage
        pmax = plant["pmax"]
        if plant["type"] == "windturbine":
            pmax = plant["pmax"] * wind_percent

        plants_with_cost.append(
            PowerPlantWithCost(
                name=plant["name"],
                type=plant["type"],
                efficiency=plant["efficiency"],
                pmin=plant["pmin"],
                pmax=pmax,
                cost_per_mwh=cost,
            )
        )

    # Sort by merit order (cost, then by pmax descending to prefer larger plants)
    plants_with_cost.sort(key=lambda p: (p.cost_per_mwh, -p.pmax))

    logger.info("Merit order:")
    for plant in plants_with_cost:
        logger.info(
            f"  {plant.name}: {plant.cost_per_mwh:.2f} €/MWh, pmin={plant.pmin}, pmax={plant.pmax}"
        )

    # Allocate power using greedy algorithm with pmin constraints
    remaining_load = load
    # First pass: allocate power from cheapest to most expensive
    for plant in plants_with_cost:
        if remaining_load <= 0.01:
            break

        # Skip if can't use this plant
        if plant.pmax == 0:
            continue

        # Allocate based on pmin constraints
        if plant.pmin > 0:
            if remaining_load >= plant.pmin:
                allocation = min(remaining_load, plant.pmax)
                plant.power = allocation
                remaining_load -= allocation
        else:
            allocation = min(remaining_load, plant.pmax)
            plant.power = allocation
            remaining_load -= allocation

    # Second pass: handle remaining load when pmin constraints prevented exact match
    if remaining_load > 0.01:
        # Try to use plants with pmin=0 first for small remaining loads
        for plant in plants_with_cost:
            if plant.power == 0 and plant.pmin == 0 and plant.pmax > 0:
                allocation = min(remaining_load, plant.pmax)
                plant.power = allocation
                remaining_load -= allocation
                if remaining_load <= 0.01:
                    break

        # If still remaining, increase power of already running plants
        if remaining_load > 0.01:
            for plant in plants_with_cost:
                if plant.power > 0 and plant.power < plant.pmax:
                    increase = min(remaining_load, plant.pmax - plant.power)
                    plant.power += increase
                    remaining_load -= increase
                    if remaining_load <= 0.01:
                        break

    # Third pass: handle overproduction
    if remaining_load < -0.01:
        overproduction = -remaining_load
        # Try to reduce from most expensive plants first
        for plant in reversed(plants_with_cost):
            if plant.power > plant.pmin:
                # Calculate maximum we can reduce
                max_reduction = plant.power - plant.pmin
                reduction = min(overproduction, max_reduction)
                plant.power -= reduction
                overproduction -= reduction
                if overproduction <= 0.01:
                    break
            elif plant.power > 0 and plant.pmin == 0:
                # Can reduce to zero
                reduction = min(overproduction, plant.power)
                plant.power -= reduction
                overproduction -= reduction
                if overproduction <= 0.01:
                    break

    # Round all values to 0.1 MW precision
    for plant in plants_with_cost:
        plant.power = round(plant.power, 1)

    # Prepare response
    result = []
    for plant in powerplants:  # Maintain original order
        plant_data = next(p for p in plants_with_cost if p.name == plant["name"])
        result.append({"name": plant_data.name, "p": plant_data.power})

    # Validate solution
    total_production = sum(p.power for p in plants_with_cost)
    logger.info(
        f"Total production: {total_production} MWh, Load: {load} MWh, Difference: {total_production - load}"
    )

    if abs(total_production - load) > 0.1:
        logger.error(f"Production ({total_production}) does not match load ({load})")
        # Final adjustment: distribute the remaining difference
        diff = load - total_production

        # Get the plants that have the same cost and distribute the values equally
        # Group plants by cost (with tolerance for floating point comparison)
        cost_groups = {}
        for plant in plants_with_cost:
            # Round cost to 2 decimals to group similar costs
            cost_key = round(plant.cost_per_mwh, 2)
            if cost_key not in cost_groups:
                cost_groups[cost_key] = []
            cost_groups[cost_key].append(plant)

        logger.info(
            f"Cost groups: {[(cost, [p.name for p in plants]) for cost, plants in cost_groups.items()]}"
        )

        # Try to rebalance within same-cost groups if we need more power
        if diff > 0:
            for cost, group in sorted(cost_groups.items()):
                # Only consider groups with at least one active plant
                active_plants = [p for p in group if p.power > 0]

                if len(group) > 1 and len(active_plants) > 0:
                    # Calculate totals for this cost group
                    total_current = sum(p.power for p in group)
                    total_capacity = sum(p.pmax for p in group)
                    total_min = sum(p.pmin for p in group)

                    # Check if redistributing can help meet the load
                    target_load = total_current + diff

                    if total_min <= target_load <= total_capacity:
                        logger.info(
                            f"Rebalancing {len(group)} plants with cost {cost}: current={total_current}, target={target_load}"
                        )

                        # Redistribute proportionally among all plants in group
                        for p in group:
                            share = (p.pmax / total_capacity) * target_load
                            if share >= p.pmin or (p.pmin == 0 and share > 0):
                                p.power = min(share, p.pmax)
                            else:
                                p.power = 0  # Can't use this plant if share < pmin

                        # Recalculate diff
                        new_total = sum(p.power for p in group)
                        diff = load - (total_production - total_current + new_total)

                        logger.info(
                            f"After rebalance: {[(p.name, p.power) for p in group]}, remaining diff={diff}"
                        )

                        if abs(diff) <= 0.1:
                            break

        # Find a plant that can absorb the remaining difference
        for plant in plants_with_cost:
            if diff > 0:  # Need more power
                if plant.power < plant.pmax:
                    increase = min(diff, plant.pmax - plant.power)
                    plant.power += increase
                    diff -= increase
            else:  # Need less power
                if plant.power > plant.pmin:
                    decrease = min(-diff, plant.power - plant.pmin)
                    plant.power -= decrease
                    diff += decrease

            if abs(diff) <= 0.1:
                break

        # Update result after adjustment
        result = []
        for plant in powerplants:
            plant_data = next(p for p in plants_with_cost if p.name == plant["name"])
            plant_data.power = round(plant_data.power, 1)
            result.append({"name": plant_data.name, "p": plant_data.power})

        total_production = sum(p.power for p in plants_with_cost)
        logger.info(
            f"After adjustment - Total: {total_production} MWh, Load: {load} MWh"
        )

    return result
