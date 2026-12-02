from threading import Lock

from sentence_transformers import SentenceTransformer

from app.core.profiler import profile, logger


class EmbeddingService:

    MODEL_NAME = "all-MiniLM-L6-v2"

    _shared_model = None
    _model_lock = Lock()

    def __init__(self):
        self.model = self._get_model()

    @classmethod
    def _get_model(cls):

        if cls._shared_model is None:

            with cls._model_lock:

                if cls._shared_model is None:

                    with profile("embedding.initialize"):

                        cls._shared_model = SentenceTransformer(
                            cls.MODEL_NAME
                        )

                    logger.info(
                        "[EMBEDDING] Shared model initialized"
                    )

        return cls._shared_model

    def embed_text(self, text: str) -> list[float]:

        with profile("embedding.encode_single"):

            embedding = self.model.encode(
                text,
                normalize_embeddings=True,
            )

            return embedding.tolist()

    def generate_embedding(self, text: str) -> list[float]:

        return self.embed_text(text)

    def embed_texts(
        self,
        texts: list[str],
    ) -> list[list[float]]:

        with profile("embedding.encode_batch"):

            embeddings = self.model.encode(
                texts,
                normalize_embeddings=True,
            )

            return embeddings.tolist()