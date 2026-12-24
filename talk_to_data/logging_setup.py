import logging

FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"


def configure_logging(level: int = logging.INFO) -> None:
    """Called once by each entry point (app, eval runner); library code only calls
    logging.getLogger. Safe to call repeatedly: Streamlit reruns the script on
    every interaction, and a second handler would print each line twice."""
    log = logging.getLogger("talk_to_data")
    if log.handlers:
        return
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter(FORMAT, datefmt="%H:%M:%S"))
    log.addHandler(handler)
    log.setLevel(level)
    # Our own handler is enough; propagating would duplicate lines if the host
    # (Streamlit, pytest) also configured the root logger.
    log.propagate = False
