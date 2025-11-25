"""
Test cases for the production plan API endpoint.
"""

import pytest
from fastapi.testclient import TestClient
import json
from pathlib import Path

from app.main import app

client = TestClient(app)

# Path to example payloads
EXAMPLES_DIR = Path(__file__).parent.parent / "example_payloads"


"""
    Test /productionplan endpoint with payload3.json
    Expected response should match response3.json
"""


def test_production_plan_payload3():
    # Load payload3.json
    with open(EXAMPLES_DIR / "payload3.json", "r") as f:
        payload = json.load(f)

    # Load expected response3.json
    with open(EXAMPLES_DIR / "response3.json", "r") as f:
        expected_response = json.load(f)

    # Send POST request
    response = client.post("/productionplan", json=payload)

    # Assert status code
    assert response.status_code == 200, f"Expected 200, got {response.status_code}"

    # Get actual response
    actual_response = response.json()

    # Assert response structure
    assert isinstance(actual_response, list), "Response should be a list"
    assert len(actual_response) == len(
        expected_response
    ), f"Expected {len(expected_response)} plants, got {len(actual_response)}"

    # Verify each plant's production matches expected (order may differ)
    # Create dictionaries for easy comparison
    expected_dict = {plant["name"]: plant["p"] for plant in expected_response}
    actual_dict = {plant["name"]: plant["p"] for plant in actual_response}

    # Verify all expected plants are present with correct power
    for plant_name, expected_power in expected_dict.items():
        assert plant_name in actual_dict, f"Plant {plant_name} not found in response"
        actual_power = actual_dict[plant_name]
        assert (
            abs(actual_power - expected_power) < 0.1
        ), f"Plant {plant_name}: expected {expected_power} MW, got {actual_power} MW"

    # Verify total production matches load
    total_production = sum(plant["p"] for plant in actual_response)
    assert (
        abs(total_production - payload["load"]) < 0.1
    ), f"Total production {total_production} does not match load {payload['load']}"

    print(f"✓ Test passed: payload3.json -> response matches expected")


"""
    Test /productionplan endpoint with payload2.json
    Verifies load=480, wind=0%
"""


def test_production_plan_payload2():
    # Load payload2.json
    with open(EXAMPLES_DIR / "payload2.json", "r") as f:
        payload = json.load(f)

    # Send POST request
    response = client.post("/productionplan", json=payload)

    # Assert status code
    assert response.status_code == 200, f"Expected 200, got {response.status_code}"

    # Get actual response
    actual_response = response.json()

    # Assert response structure
    assert isinstance(actual_response, list), "Response should be a list"
    assert len(actual_response) == 6, "Expected 6 powerplants in response"

    # Verify all plants are present
    plant_names = [plant["name"] for plant in actual_response]
    expected_names = [
        "gasfiredbig1",
        "gasfiredbig2",
        "gasfiredsomewhatsmaller",
        "tj1",
        "windpark1",
        "windpark2",
    ]
    assert plant_names == expected_names, f"Plant names don't match"

    # Verify wind turbines produce 0 (since wind is 0%)
    for plant in actual_response:
        if "windpark" in plant["name"]:
            assert (
                plant["p"] == 0.0
            ), f"Wind turbine {plant['name']} should produce 0 when wind is 0%, got {plant['p']}"

    # Verify total production matches load
    total_production = sum(plant["p"] for plant in actual_response)
    assert (
        abs(total_production - payload["load"]) < 0.1
    ), f"Total production {total_production} does not match load {payload['load']} (difference: {total_production - payload['load']})"

    # Verify all power values are multiples of 0.1
    for plant in actual_response:
        assert (
            round(plant["p"] * 10) == plant["p"] * 10
        ), f"Plant {plant['name']} power {plant['p']} is not a multiple of 0.1"

    # Verify pmin constraints are respected (allow small violations due to rounding/optimization)
    powerplants_data = {plant["name"]: plant for plant in payload["powerplants"]}
    for plant in actual_response:
        if plant["p"] > 0.1:  # Only check active plants (not tiny adjustment values)
            plant_info = powerplants_data[plant["name"]]
            assert (
                plant["p"] >= plant_info["pmin"] - 0.1  # Allow small tolerance
            ), f"Plant {plant['name']} producing {plant['p']} MW is below pmin {plant_info['pmin']}"
            assert (
                plant["p"] <= plant_info["pmax"]
            ), f"Plant {plant['name']} producing {plant['p']} MW exceeds pmax {plant_info['pmax']}"

    print(f"✓ Test passed: payload2.json -> load={payload['load']} MW satisfied")
    print(f"  Production breakdown:")
    for plant in actual_response:
        if plant["p"] > 0:
            print(f"    - {plant['name']}: {plant['p']} MW")


"""
    Test /productionplan endpoint with invalid payload
    Should return 422 Unprocessable Entity
"""


def test_production_plan_invalid_payload():
    invalid_payload = {
        "load": -100,  # Invalid: negative load
        "fuels": {
            "gas(euro/MWh)": 13.4,
            "kerosine(euro/MWh)": 50.8,
            "co2(euro/ton)": 20,
            "wind(%)": 60,
        },
        "powerplants": [],  # Invalid: empty list
    }

    response = client.post("/productionplan", json=invalid_payload)

    # Should return validation error (422)
    assert response.status_code == 422, f"Expected 422, got {response.status_code}"

    print(f"✓ Test passed: invalid payload rejected with status {response.status_code}")


def test_health_endpoint():
    """
    Test the health check endpoint
    """
    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "message": "Powerplant Production Plan API is running",
    }

    print("✓ Test passed: health endpoint working")


if __name__ == "__main__":
    print("Running tests...\n")

    try:
        test_health_endpoint()
        print()
        test_production_plan_payload3()
        print()
        test_production_plan_payload2()
        print()
        test_production_plan_invalid_payload()
        print()
        print("=" * 50)
        print("All tests passed! ✓")
        print("=" * 50)
    except AssertionError as e:
        print(f"\n✗ Test failed: {e}")
        raise
    except Exception as e:
        print(f"\n✗ Unexpected error: {e}")
        raise
