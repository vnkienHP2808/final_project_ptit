"""What POST /ai/chat accepts as a question."""

import pytest
from pydantic import ValidationError

from app.entrypoints.schemas import ChatRequest


@pytest.mark.parametrize("blank", ["", "   ", "\n\t ", "\u00a0"])
def test_a_question_without_text_is_refused(blank):
    with pytest.raises(ValidationError):
        ChatRequest(session_id="s", question=blank)


def test_a_question_is_kept_as_typed():
    assert ChatRequest(session_id="s", question=" VAT?\n").question == " VAT?\n"
