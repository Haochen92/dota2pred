from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from live_orchestrator_app.app_container import _configure_hero_map


pytestmark = pytest.mark.asyncio


async def test_configure_hero_map_awaits_async_db_resource():
    session = MagicMock()
    session_context = AsyncMock()
    session_context.__aenter__.return_value = session
    session_factory = MagicMock(return_value=session_context)
    container = SimpleNamespace(
        db_session_factory=AsyncMock(return_value=session_factory),
        hero_map=MagicMock(),
    )
    hero_map = {1: "Anti-Mage", 2: "Axe"}
    repository = MagicMock()
    repository.get_hero_id_map = AsyncMock(return_value=hero_map)

    with patch(
        "live_orchestrator_app.app_container.HeroesRepository",
        return_value=repository,
    ) as repository_type:
        result = await _configure_hero_map(container)

    assert result == hero_map
    container.db_session_factory.assert_awaited_once_with()
    session_factory.assert_called_once_with()
    repository_type.assert_called_once_with(session=session)
    repository.get_hero_id_map.assert_awaited_once_with()
    container.hero_map.override.assert_called_once()
