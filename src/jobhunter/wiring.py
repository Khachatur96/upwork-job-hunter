"""Build the real components from settings (kept out of the API/CLI so tests can swap parts)."""

from dataclasses import dataclass

import anthropic

from sqlalchemy.orm import Session, sessionmaker

from jobhunter.config import Settings
from jobhunter.db import make_session_factory
from jobhunter.llm import ClaudeJudge, JobJudge
from jobhunter.notifier import ConsoleNotifier, Notifier, TelegramNotifier
from jobhunter.profile_store import ProfileStore
from jobhunter.sources import JobSource, build_source


@dataclass
class App:
    settings: Settings
    session_factory: sessionmaker[Session]
    source: JobSource
    store: ProfileStore
    judge: JobJudge
    notifier: Notifier


def build_app(settings: Settings) -> App:
    if settings.telegram_bot_token and settings.telegram_chat_id:
        notifier: Notifier = TelegramNotifier(settings.telegram_bot_token, settings.telegram_chat_id)
    else:
        notifier = ConsoleNotifier()
    return App(
        settings=settings,
        session_factory=make_session_factory(settings.database_url),
        source=build_source(settings),
        store=ProfileStore.persistent(settings.chroma_dir),
        judge=ClaudeJudge(
            settings.llm_model,
            settings.llm_effort,
            # With no key, the SDK falls back to ANTHROPIC_API_KEY / `ant auth login`.
            client=anthropic.Anthropic(api_key=settings.anthropic_api_key)
            if settings.anthropic_api_key else None,
        ),
        notifier=notifier,
    )
