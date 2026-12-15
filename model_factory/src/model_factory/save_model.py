import bentoml
from dota_oracle_common.models.inference.schema import ModelMetaData
from dota_oracle_common.utils.set_logging import get_logger

logger = get_logger(__name__)


def save_sklearn_model(model, model_name: str, metadata: ModelMetaData):
    """Save a fitted scikit-learn model to the BentoML model store with its metadata.

    Called from the training notebooks (`notebook/pro_matches_model.ipynb` and
    `notebook/pub_matches_model.ipynb`). Each call creates a new version of `model_name`,
    and the inference service loads the `latest` version when it starts.
    """
    logger.info(f"attempting to save model {model_name}")
    saved_model = bentoml.sklearn.save_model(
        name=model_name, model=model, signatures={"predict": {"batchable": True}}, metadata=metadata.model_dump()
    )

    logger.info(f"Model saved: {saved_model}")
