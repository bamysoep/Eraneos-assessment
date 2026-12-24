import logging
import time

from talk_to_data.answering import AnswerStrategy, default_strategies
from talk_to_data.db.base import Database
from talk_to_data.llm.base import LLMClient
from talk_to_data.models import LLMError, Message, PipelineResult, Verdict
from talk_to_data.understand import understand

logger = logging.getLogger(__name__)

LLM_FAILED = (
    "The language model is unavailable or gave an unusable reply. Please try again."
)
UNEXPECTED = "Something went wrong on my side. Please try again."


class Pipeline:
    """Understand the question, then delegate to the strategy for its verdict."""

    def __init__(
        self,
        llm: LLMClient,
        db: Database,
        strategies: dict[Verdict, AnswerStrategy] | None = None,
    ):
        self._llm = llm
        self._db = db
        self._strategies = strategies or default_strategies(llm, db)

    def ask(
        self, question: str, history: list[Message] | None = None
    ) -> PipelineResult:
        """Never raises: failures become a PipelineResult with `failed=True`."""
        started = time.monotonic()
        logger.info("question: %.200s", question)
        try:
            analysis = understand(self._llm, self._db, question, history or [])
            logger.info(
                "understood in %.1fs: verdict=%s standalone=%.200s",
                _since(started),
                analysis.verdict,
                analysis.standalone_question,
            )
            result = self._strategies[analysis.verdict].handle(analysis)
            logger.info("answered in %.1fs: failed=%s", _since(started), result.failed)
            return result
        except LLMError:
            logger.exception("LLM call failed")
            return PipelineResult(Verdict.OUT_OF_SCOPE, LLM_FAILED, failed=True)
        except Exception:
            # Boundary handler: log the details, show the user a generic message.
            logger.exception("Unexpected pipeline error")
            return PipelineResult(Verdict.OUT_OF_SCOPE, UNEXPECTED, failed=True)


def _since(started: float) -> float:
    return time.monotonic() - started
