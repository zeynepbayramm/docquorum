"""Study mode: turns lecture notes into a quiz."""

from docquorum.education.quiz import (
    MultipleChoice,
    OpenQuestion,
    Quiz,
    QuizError,
    generate_quiz,
)

__all__ = ["MultipleChoice", "OpenQuestion", "Quiz", "QuizError", "generate_quiz"]
