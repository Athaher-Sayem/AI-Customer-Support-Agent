from django.core.management.base import BaseCommand, CommandError

from apps.common.llm import LLMError, check_llm_connection


class Command(BaseCommand):
    help = (
        "Manual live check: verifies the configured LLM model is listed by the provider "
        "and performs one tiny chat round-trip. Never prints the API key."
    )

    def handle(self, *args, **options):
        try:
            result = check_llm_connection()
        except LLMError as exc:
            raise CommandError(f"LLM smoke check failed: {exc}") from exc
        if result["models_checked"]:
            if result["model_available"]:
                self.stdout.write(
                    f"Model {result['model']} is available in the provider model list."
                )
            else:
                sample = ", ".join(result["available_models"][:20])
                self.stdout.write(
                    self.style.WARNING(
                        f"Model {result['model']} was not found in the provider model list. "
                        f"Available models include: {sample}"
                    )
                )
        else:
            self.stdout.write("Provider model list not reachable; skipped availability check.")
        self.stdout.write(f"Reply: {result['reply']}")
        self.stdout.write(f"Usage: {result['usage']}")
