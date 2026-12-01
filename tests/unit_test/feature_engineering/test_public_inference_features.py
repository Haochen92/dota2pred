import inspect
import random
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from dota_oracle_common.constants.hyperparam_config import HERO_FEATURES_HYPERPARAMS
from dota_oracle_common.models.api.schema import PublicMatchPredictionDTO
from dota_oracle_pipeline.feature_engineering.batch.hero_wr_features.decay import (
    BatchHeroWinrateDecayFeatureGenerator,
)
from dota_oracle_pipeline.feature_engineering.public_inference_features import (
    _calculate_decayed_hero_stats,
    _calculate_feature_from_stats,
    create_public_inference_features,
)

RADIANT_SLOTS = (0, 1, 2, 3, 4)
DIRE_SLOTS = (128, 129, 130, 131, 132)
START = datetime(2025, 1, 1, tzinfo=timezone.utc)


def _dto(radiant: list[int], dire: list[int], start_time: datetime = START) -> PublicMatchPredictionDTO:
    return PublicMatchPredictionDTO(match_id=0, start_time=start_time, radiant_heroes=radiant, dire_heroes=dire)


def _match(match_id: int, start_time: datetime, radiant: list[int], dire: list[int], radiant_win: bool):
    """A row readable both by the serving code (PublicMatchTable shape) and the batch generator (MatchTable shape)."""
    fields = {
        "match_id": match_id,
        "start_time": start_time,
        "radiant_win": radiant_win,
        "outcome": SimpleNamespace(radiant_win=radiant_win),
    }
    fields.update({f"slot_{s}_hero_id": h for s, h in zip(RADIANT_SLOTS, radiant)})
    fields.update({f"slot_{s}_hero_id": h for s, h in zip(DIRE_SLOTS, dire)})
    return SimpleNamespace(**fields)


def test_feature_is_difference_of_team_mean_win_rates() -> None:
    """
    The public model is trained on mean(radiant hero WR) - mean(dire hero WR).
    Radiant heroes at 60%, dire heroes at 50% must give 0.10, not the 0.50 a sum would give.
    """
    radiant, dire = [1, 2, 3, 4, 5], [6, 7, 8, 9, 10]
    games = {h: 100.0 for h in radiant + dire}
    wins = {**{h: 60.0 for h in radiant}, **{h: 50.0 for h in dire}}

    # prior_count=0 so the smoothed win rate equals the raw win rate
    feature = _calculate_feature_from_stats(wins, games, _dto(radiant, dire), prior_mean=0.5, prior_count=0.0)

    assert feature == pytest.approx(0.10)


def test_feature_matches_training_feature_generator() -> None:
    """
    Serving must reproduce the training feature: per-slot win rates from the batch decay
    generator, averaged per team and differenced (as in pub_matches_model.ipynb).
    """
    rng = random.Random(7)
    hp = HERO_FEATURES_HYPERPARAMS

    history = []
    for i in range(400):
        heroes = rng.sample(range(1, 31), 10)
        history.append(
            _match(i + 1, START + timedelta(hours=6 * i), heroes[:5], heroes[5:], radiant_win=rng.random() < 0.5)
        )

    target_heroes = rng.sample(range(1, 31), 10)
    radiant, dire = target_heroes[:5], target_heroes[5:]
    target_time = START + timedelta(hours=6 * 400)
    target = _match(9999, target_time, radiant, dire, radiant_win=True)

    # Training side
    rows, _ = BatchHeroWinrateDecayFeatureGenerator().generate(
        history + [target], prior_mean=hp.prior_mean, prior_count=hp.prior_count, half_life_days=hp.half_life_days
    )
    row = rows[-1]
    assert row.match_id == 9999
    radiant_avg = sum(getattr(row, f"hero_{s}_win_rate") for s in RADIANT_SLOTS) / 5
    dire_avg = sum(getattr(row, f"hero_{s}_win_rate") for s in DIRE_SLOTS) / 5
    expected = radiant_avg - dire_avg

    # Serving side
    wins, games = _calculate_decayed_hero_stats(
        rows=history, target_heroes=set(target_heroes), start_time=target_time, half_life_days=hp.half_life_days
    )
    actual = _calculate_feature_from_stats(
        wins, games, _dto(radiant, dire, target_time), prior_mean=hp.prior_mean, prior_count=hp.prior_count
    )

    assert expected != 0.0
    assert actual == pytest.approx(expected, abs=1e-9)


def test_defaults_come_from_central_hero_hyperparams() -> None:
    """The API calls the feature builder with no overrides, so its defaults must be the trained values."""
    params = inspect.signature(create_public_inference_features).parameters

    assert params["prior_mean"].default == HERO_FEATURES_HYPERPARAMS.prior_mean
    assert params["prior_count"].default == HERO_FEATURES_HYPERPARAMS.prior_count
    assert params["half_life_days"].default == HERO_FEATURES_HYPERPARAMS.half_life_days
