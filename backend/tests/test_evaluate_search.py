import io

import pytest
from django.core.management import CommandError, call_command

from apps.knowledge.management.commands.evaluate_search import score
from apps.knowledge.models import Chunk
from apps.tenants.models import Business


def test_score():
    result = score([1, 2, None, 1])
    assert result == {"first": 0.5, "top": 0.75, "mrr": 0.625}


@pytest.mark.django_db
def test_command_reports_and_saves_nothing(fake_embeddings):
    out = io.StringIO()
    call_command("evaluate_search", stdout=out, stderr=io.StringIO())
    assert "| Hybrid | All |" in out.getvalue()
    assert not Chunk.objects.exists()
    assert not Business.objects.exists()


@pytest.mark.django_db
def test_command_fails_below_the_minimum(fake_embeddings):
    with pytest.raises(CommandError):
        call_command("evaluate_search", min_top=1.01, stdout=io.StringIO(), stderr=io.StringIO())
