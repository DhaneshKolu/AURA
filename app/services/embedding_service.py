from threading import Lock, Thread
from time import perf_counter


from app.core.profiler import profile, logger


class EmbeddingService:
    MODEL_NAME = "all-MiniLM-L6-v2"

    _shared_model = None
    startup = {}
    _model_lock = Lock()

    _state_lock = Lock()
    _state = "idle"
    _warming = False

    def __init__(self):
        self.model = self._get_model()

    @classmethod
    def status(cls):
        # Independent of _model_lock so status stays responsive during imports.
        with cls._state_lock:
            if cls._state == "ready":
                return {"state": "ready", **cls.startup}
            return {"state": "loading" if cls._warming else cls._state}

    @classmethod
    def start_warmup(cls):
        with cls._state_lock:
            if cls._warming or cls._state in {"loading", "ready"}:
                return
            cls._warming = True
        try:
            Thread(target=cls._warm_cached, name="aura-encoder", daemon=False).start()
        except RuntimeError:
            with cls._state_lock:
                cls._warming = False
                cls._state = "failed"
            logger.exception("Could not start background encoder loading")

    @classmethod
    def _warm_cached(cls):
        try:
            cls._get_model(cache_only=True)
        except Exception:
            logger.warning(
                "Encoder warmup failed. On-demand loading remains available.",
                exc_info=True,
            )
        finally:
            with cls._state_lock:
                cls._warming = False

    @classmethod
    def _get_model(cls, *, cache_only=False):
        if cls._shared_model is not None:
            return cls._shared_model

        with cls._model_lock:
            if cls._shared_model is None:
                with cls._state_lock:
                    cls._state = "loading"
                try:
                    with profile("embedding.initialize"):
                        model = cls._load_model(cache_only=cache_only)
                except Exception:
                    with cls._state_lock:
                        cls._state = "failed"
                    raise
                with cls._state_lock:
                    cls._shared_model = model
                    cls._state = "ready"
                logger.info("[EMBEDDING] Shared model initialized")
            return cls._shared_model

    @classmethod
    def _load_model(cls, *, cache_only=False):
        start = perf_counter()
        from sentence_transformers import SentenceTransformer

        imported = perf_counter()
        stats = {"import_ms": round((imported - start) * 1000, 2)}
        logger.info("[EMBEDDING] Dependency import %.2f ms", stats["import_ms"])

        try:
            model = SentenceTransformer(
                cls.MODEL_NAME,
                local_files_only=True,
            )

            stats["source"] = "local cache"
        except OSError:
            if cache_only:
                raise
            stats["cache_miss_ms"] = round((perf_counter() - imported) * 1000, 2)
            logger.warning("[EMBEDDING] Cache unavailable, attempting online load")
            imported = perf_counter()
            model = SentenceTransformer(cls.MODEL_NAME)
            stats["source"] = "online fallback"

        stats["model_load_ms"] = round((perf_counter() - imported) * 1000, 2)
        cls.startup = stats
        logger.info("[EMBEDDING] Startup %s", stats)
        return model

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
