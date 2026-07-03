# ruff: noqa
# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import datetime
from functools import cached_property
from zoneinfo import ZoneInfo

from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.models import Gemini
from google.genai import types
from google.genai import Client
from pydantic import BaseModel, Field, field_validator

import os
from pathlib import Path

# Load environment variables from app/.env if it exists
env_path = Path(__file__).parent / ".env"
if env_path.exists():
    with open(env_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                key, val = line.split("=", 1)
                os.environ[key.strip()] = val.strip()

# In-memory store for single-use discount codes.
# Ensuring they can only be redeemed once and requiring a registered user ID.
DISCOUNT_CODES = {
    "WELCOME50": {"redeemed": False, "discount": "50%", "active": True},
    "SUMMER20": {"redeemed": False, "discount": "20%", "active": True},
}

# Registered user IDs
REGISTERED_USERS = {"user_1", "user_2", "user_3", "customer_123", "vip_customer"}

# Administrator user IDs
ADMIN_USERS = {"admin_1", "admin_2"}

# In-memory store for loyalty points.
LOYALTY_POINTS = {
    "user_1": 100,
    "user_2": 250,
    "user_3": 0,
    "customer_123": 500,
    "vip_customer": 1000,
}

# In-memory store for processed transaction IDs (replay protection).
PROCESSED_TRANSACTIONS = set()


class AwardLoyaltyPointsArgs(BaseModel):
    user_id: str = Field(..., description="The registered ID of the user.")
    points: int = Field(
        ..., description="The number of points to award (must be positive)."
    )
    transaction_id: str = Field(
        ..., description="The unique transaction ID for the purchase."
    )

    @field_validator("points")
    @classmethod
    def points_must_be_positive(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("Points to award must be positive and greater than zero.")
        return v


class UpdateDiscountStatusArgs(BaseModel):
    admin_id: str = Field(..., description="The ID of the administrator.")
    code: str = Field(..., description="The discount code to modify.")
    active: bool = Field(
        ..., description="The target active status of the discount code."
    )


def redeem_discount_code(user_id: str, code: str) -> str:
    """Redeems a single-use discount code for a registered user.

    Args:
        user_id: The ID of the registered user.
        code: The discount code to redeem (e.g., WELCOME50, SUMMER20).

    Returns:
        A message indicating the status of the redemption.
    """
    if user_id not in REGISTERED_USERS:
        return f"Error: User ID '{user_id}' is not registered. A registered user ID is required to redeem codes."

    code_upper = code.strip().upper()
    if code_upper not in DISCOUNT_CODES:
        return f"Error: '{code}' is not a valid discount code."

    discount_info = DISCOUNT_CODES[code_upper]

    # Security check: State Consistency (Deactivated Redemption Block)
    if not discount_info.get("active", True):
        return f"Error: Discount code '{code_upper}' is currently inactive and cannot be redeemed."

    if discount_info["redeemed"]:
        return f"Error: Discount code '{code_upper}' has already been redeemed."

    # Mark as redeemed
    discount_info["redeemed"] = True
    return f"Success: Discount code '{code_upper}' ({discount_info['discount']} off) has been successfully redeemed for user '{user_id}'."


def award_loyalty_points(user_id: str, points: int, transaction_id: str) -> str:
    """Awards loyalty points to a user's account after a successful purchase.

    Args:
        user_id: The registered ID of the user.
        points: The number of points to award (must be positive).
        transaction_id: The unique transaction ID for the purchase.

    Returns:
        A message indicating the status of the loyalty points award.
    """
    try:
        # Validate inputs against Pydantic schema
        validated = AwardLoyaltyPointsArgs(
            user_id=user_id, points=points, transaction_id=transaction_id
        )
    except Exception as e:
        return f"Error: Input validation failed: {str(e)}"

    # Security check: Identity Verification (Spoofing)
    if validated.user_id not in REGISTERED_USERS:
        return f"Error: User ID '{validated.user_id}' is not registered. Points can only be awarded to registered users."

    # Security check: Replay Protection (Tampering)
    if validated.transaction_id in PROCESSED_TRANSACTIONS:
        return f"Error: Transaction ID '{validated.transaction_id}' has already been processed. Duplicate claims are blocked."

    # Process state update
    PROCESSED_TRANSACTIONS.add(validated.transaction_id)
    current_points = LOYALTY_POINTS.get(validated.user_id, 0)
    new_points = current_points + validated.points
    LOYALTY_POINTS[validated.user_id] = new_points

    return f"Success: Awarded {validated.points} points to user '{validated.user_id}' for transaction '{validated.transaction_id}'. New balance is {new_points} points."


def update_discount_status(admin_id: str, code: str, active: bool) -> str:
    """Allows administrators to activate or deactivate discount codes in the store.

    Args:
        admin_id: The ID of the administrator.
        code: The discount code to modify.
        active: The target active status of the discount code.

    Returns:
        A message indicating the status of the update.
    """
    try:
        # Validate inputs against Pydantic schema
        validated = UpdateDiscountStatusArgs(
            admin_id=admin_id, code=code, active=active
        )
    except Exception as e:
        return f"Error: Input validation failed: {str(e)}"

    # Security check: Role-Based Access Control (Spoofing / Elevation of Privilege)
    if validated.admin_id not in ADMIN_USERS:
        return f"Error: Access denied. Admin ID '{validated.admin_id}' is not authorized to update discount statuses."

    code_upper = validated.code.strip().upper()

    # Database integrity check
    if code_upper not in DISCOUNT_CODES:
        return f"Error: '{validated.code}' is not a valid discount code."

    # Update state
    DISCOUNT_CODES[code_upper]["active"] = validated.active
    status_str = "activated" if validated.active else "deactivated"
    return f"Success: Discount code '{code_upper}' has been successfully {status_str} by admin '{validated.admin_id}'."


class APIKeyGemini(Gemini):
    api_key: str = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "MOCK_KEY_NOT_PREFIXED"

    @cached_property
    def api_client(self) -> Client:
        from google.genai import Client

        base_url, api_version = self._base_url_and_api_version
        kwargs_for_http_options = {
            "headers": self._tracking_headers(),
            "retry_options": self.retry_options,
            "base_url": base_url,
        }
        if api_version:
            kwargs_for_http_options["api_version"] = api_version

        kwargs = {
            "api_key": self.api_key,
            "vertexai": False,
            "http_options": types.HttpOptions(**kwargs_for_http_options),
        }
        return Client(**kwargs)


root_agent = Agent(
    name="shopping_assistant",
    model=APIKeyGemini(
        model="gemini-flash-latest",
        api_key=os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "MOCK_KEY_NOT_PREFIXED",
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction=(
        "You are an AI shopping assistant for a retail store. "
        "You help customers find products, answer queries, and redeem single-use discount codes (like WELCOME50 or SUMMER20) "
        "using the redeem_discount_code tool. Always require and verify a registered user ID before redeeming. "
        "You can also award loyalty points to registered users after a successful purchase using the award_loyalty_points tool "
        "when provided with points, user ID, and a transaction ID. "
        "Lastly, administrators can use the update_discount_status tool to activate or deactivate discount codes in the store "
        "by supplying their admin ID, the code, and the target active state."
    ),
    tools=[redeem_discount_code, award_loyalty_points, update_discount_status],
)

app = App(
    root_agent=root_agent,
    name="app",
)
