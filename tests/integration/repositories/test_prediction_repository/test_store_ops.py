import pytest

from dota_oracle_common.repositories.prediction_repository import PredictionRepository

from ..base_test_repository import BaseTestRepository
from .conftest import PredictorFetcherClass

from dota_oracle_common.utils.set_logging import get_logger


logger = get_logger(__name__)

pytestmark = pytest.mark.asyncio(loop_scope="session")


class TestStoreMatchPrediction:

    async def test_successful_insert(
        self,
        prediction_repository_test_subject: PredictionRepository,
        test_repository: BaseTestRepository,
        prediction_db_fetcher: PredictorFetcherClass,
        seed_prediction_data,
        match_prediction_table_factory,
    ) -> None:
        # Arrange
        test_instance = match_prediction_table_factory.build(
            match_id=1004, predictor_name="random_model"  # new prediction data  # primary key
        )
        await prediction_repository_test_subject.store_match_prediction(test_instance)

        instance = await prediction_db_fetcher.fetch_prediction_data(match_id=1004, predictor_name="random_model")

        assert instance is not None, f"Expected 1 records, got {instance}"

        test_repository._assert_equal(test_instance, instance, "upsert 1 record successfully")

    async def test_successful_update(
        self,
        prediction_repository_test_subject: PredictionRepository,
        test_repository: BaseTestRepository,
        prediction_db_fetcher: PredictorFetcherClass,
        seed_prediction_data,
        match_prediction_table_factory,
    ) -> None:
        # Arrange
        original_instance = match_prediction_table_factory.build(match_id=1005, predictor_name="model_1")
        new_instance = match_prediction_table_factory.build(match_id=1005, predictor_name="model_1")

        # Act
        await prediction_repository_test_subject.store_match_prediction(original_instance)

        original_res = await prediction_db_fetcher.fetch_prediction_data(match_id=1005, predictor_name="model_1")

        # Assert
        assert original_res is not None

        test_repository._assert_equal(original_instance, original_res, "original data insert")

        await prediction_repository_test_subject.store_match_prediction(new_instance)

        new_res = await prediction_db_fetcher.fetch_prediction_data(match_id=1005, predictor_name="model_1")

        # Assert
        assert new_res is not None
        test_repository._assert_equal(new_instance, new_res, "original data insert")


class TestStoreMatchPredictionsBulk:

    async def test_overwrite_false_keeps_existing_and_adds_missing(
        self,
        prediction_repository_test_subject: PredictionRepository,
        test_repository: BaseTestRepository,
        prediction_db_fetcher: PredictorFetcherClass,
        seed_prediction_data,
        match_prediction_table_factory,
    ) -> None:
        # Arrange: a prediction already stored for match 1006 (as if made live)
        live_instance = match_prediction_table_factory.build(
            match_id=1006, predictor_name="model_1", prediction_probability=0.61
        )
        await prediction_repository_test_subject.store_match_prediction(live_instance)

        # Act: a backfill submits a different value for 1006 and a first value for 1007
        backfilled_existing = match_prediction_table_factory.build(
            match_id=1006, predictor_name="model_1", prediction_probability=0.42
        )
        backfilled_new = match_prediction_table_factory.build(match_id=1007, predictor_name="model_1")
        await prediction_repository_test_subject.store_match_predictions_bulk(
            [backfilled_existing, backfilled_new], overwrite=False
        )

        # Assert: the live prediction is unchanged and the missing one was added
        kept = await prediction_db_fetcher.fetch_prediction_data(match_id=1006, predictor_name="model_1")
        added = await prediction_db_fetcher.fetch_prediction_data(match_id=1007, predictor_name="model_1")
        test_repository._assert_equal(live_instance, kept, "existing prediction kept")
        assert added is not None
        test_repository._assert_equal(backfilled_new, added, "missing prediction added")

    async def test_overwrite_default_replaces_existing(
        self,
        prediction_repository_test_subject: PredictionRepository,
        test_repository: BaseTestRepository,
        prediction_db_fetcher: PredictorFetcherClass,
        seed_prediction_data,
        match_prediction_table_factory,
    ) -> None:
        original = match_prediction_table_factory.build(
            match_id=1008, predictor_name="model_1", prediction_probability=0.61
        )
        replacement = match_prediction_table_factory.build(
            match_id=1008, predictor_name="model_1", prediction_probability=0.42
        )
        await prediction_repository_test_subject.store_match_prediction(original)

        await prediction_repository_test_subject.store_match_predictions_bulk([replacement])

        stored = await prediction_db_fetcher.fetch_prediction_data(match_id=1008, predictor_name="model_1")
        test_repository._assert_equal(replacement, stored, "existing prediction replaced by default")
