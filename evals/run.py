"""Run evals/questions.yaml through the real pipeline and print a pass/fail table."""

from pathlib import Path

import yaml

QUESTIONS = Path(__file__).parent / "questions.yaml"


def main() -> None:
    cases = yaml.safe_load(QUESTIONS.read_text())
    # TODO: create_pipeline(), ask each question,
    # compare verdict/behaviour and checks, print results.
    raise NotImplementedError(f"{len(cases)} cases loaded")


if __name__ == "__main__":
    main()
