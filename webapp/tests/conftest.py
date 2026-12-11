"""
Test isolation for the WebApp API test-suite.

The root OLIGOBOT modules (user_manager, subscription_manager) persist
their state to JSON files whose paths are configurable through environment
variables (see config.py: USER_PROFILES_PATH, SUBSCRIPTION_DATA_PATH).

These tests must never write into the developer's real JSON stores, so we
redirect them to a temporary directory before any app module is imported.
"""

import os
import tempfile

_TEST_DATA_DIR = tempfile.mkdtemp(prefix="oligobot_webapp_test_")

os.environ.setdefault("USER_PROFILES_PATH", os.path.join(_TEST_DATA_DIR, "user_profiles.json"))
os.environ.setdefault("SUBSCRIPTION_DATA_PATH", os.path.join(_TEST_DATA_DIR, "subscription_data.json"))
os.environ.setdefault("ENVIRONMENT", "development")
os.environ.setdefault("WEBAPP_DEV_LOGIN", "true")
os.environ.setdefault("ZARINPAL_SANDBOX", "true")
os.environ.setdefault("JWT_SECRET_KEY", "test-only-secret")
