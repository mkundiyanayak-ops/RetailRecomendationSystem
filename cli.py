"""Interactive Conversational CLI for Amazon Fashion 5-Agent Retail Recommender."""
import argparse
import sys
from config import settings
from pipeline.conversational import ConversationalCLI


def main():
    parser = argparse.ArgumentParser(description="Amazon Fashion Conversational Retail Recommender CLI")
    parser.add_argument(
        "--provider",
        type=str,
        choices=["mock", "ollama", "openai", "gemini", "google"],
        default=settings.llm_provider,
        help="LLM provider (default: mock)",
    )
    parser.add_argument(
        "--query",
        "-q",
        type=str,
        default=None,
        help="Optional initial query to start the conversation",
    )

    args = parser.parse_args()

    cli = ConversationalCLI(provider=args.provider)
    cli.start(initial_query=args.query)


if __name__ == "__main__":
    main()
