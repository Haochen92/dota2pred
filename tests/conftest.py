import atexit
import os
import shutil
import tempfile

# Keep Prefect off the deployed stack while testing. The repo's .env points PREFECT_API_URL and
# PREFECT_API_DATABASE_CONNECTION_URL at compose-network hostnames (prefect-server, db) that do
# not resolve from the host, and ~/.prefect may hold a profile for a real server. With an empty
# API URL Prefect starts a temporary server on demand, here backed by a throwaway SQLite file.
# Environment variables outrank both .env and profiles; they must be set before prefect is imported.
_PREFECT_TEST_HOME = tempfile.mkdtemp(prefix="prefect-test-")
atexit.register(shutil.rmtree, _PREFECT_TEST_HOME, ignore_errors=True)
os.environ["PREFECT_HOME"] = _PREFECT_TEST_HOME
os.environ["PREFECT_API_URL"] = ""
os.environ["PREFECT_API_KEY"] = ""
os.environ["PREFECT_API_DATABASE_CONNECTION_URL"] = f"sqlite+aiosqlite:///{_PREFECT_TEST_HOME}/prefect.db"

pytest_plugins = [
    "tests.fixtures.database",
    "tests.fixtures.redis",
    "tests.fixtures.repositories",
    "tests.fixtures.bentoml",
    "tests.fixtures.pipeline_services",
    "tests.fixtures.data_providers",
    "tests.fixtures.event_processors",
    "tests.fixtures.orchestrators",
    "tests.fixtures.feature_engineering",
    "tests.fixtures.http_clients",
    "tests.fixtures.api_service",
    "tests.fixtures.api_mocks",
    "tests.factories.repository_factories",
    "tests.factories.unit_test_factory",
    "tests.factories.redis_models_factory",
    "tests.factories.api_service_factory",
]
