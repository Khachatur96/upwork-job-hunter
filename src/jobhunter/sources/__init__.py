from jobhunter.config import Settings
from jobhunter.sources.base import JobSource
from jobhunter.sources.fixture import FixtureSource
from jobhunter.sources.upwork_api import UpworkApiSource


def build_source(settings: Settings) -> JobSource:
    if settings.job_source == "fixture":
        return FixtureSource(settings.fixture_path)
    if settings.job_source == "upwork":
        if not settings.upwork_access_token:
            raise ValueError("JOB_SOURCE=upwork needs UPWORK_ACCESS_TOKEN")
        return UpworkApiSource(settings.upwork_access_token)
    raise ValueError(f"Unknown JOB_SOURCE: {settings.job_source!r}")


__all__ = ["JobSource", "FixtureSource", "UpworkApiSource", "build_source"]
