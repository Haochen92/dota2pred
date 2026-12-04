"""Unit tests for BaseRepository batch sizing against Postgres' bind-parameter limit."""

from datetime import datetime, timezone

import pytest
from sqlalchemy.dialects import postgresql

from dota_oracle_common.models.odds import MatchPaperBetTable
from dota_oracle_common.repositories.base_repository import MAX_QUERY_PARAMS, BaseRepository

pytestmark = pytest.mark.asyncio


class _RecordingSession:
    """Records the bind-parameter count of every executed statement."""

    def __init__(self):
        self.param_counts = []

    async def execute(self, stmt):
        self.param_counts.append(len(stmt.compile(dialect=postgresql.dialect()).params))


def _paper_bets(n):
    replayed_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    return [MatchPaperBetTable(match_id=i, predictor_name="model", replayed_at=replayed_at) for i in range(n)]


@pytest.mark.parametrize("method", ["_upsert_data", "_insert_data"])
async def test_wide_table_batches_stay_under_param_limit(method):
    # 18 columns x 2000 rows (the default batch size) would bind 36000 parameters.
    n_cols = len(MatchPaperBetTable.model_fields)
    n_rows = 2500
    assert n_cols * 2000 > MAX_QUERY_PARAMS

    session = _RecordingSession()
    repo = BaseRepository(session)

    await getattr(repo, method)(model_class=MatchPaperBetTable, instances=_paper_bets(n_rows))

    assert len(session.param_counts) > 1
    assert max(session.param_counts) <= MAX_QUERY_PARAMS
    assert sum(session.param_counts) == n_rows * n_cols


async def test_explicit_smaller_batch_size_is_respected():
    session = _RecordingSession()
    repo = BaseRepository(session)

    await repo._upsert_data(model_class=MatchPaperBetTable, instances=_paper_bets(25), batch_size=10)

    n_cols = len(MatchPaperBetTable.model_fields)
    assert session.param_counts == [10 * n_cols, 10 * n_cols, 5 * n_cols]
