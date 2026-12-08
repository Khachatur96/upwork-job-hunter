"""Official Upwork API source (placeholder).

Upwork removed its public RSS feeds, and scraping the site breaks its Terms of Service.
The legitimate route is the Upwork GraphQL API (https://www.upwork.com/developer):
request an API key, complete OAuth2, then query marketplace job postings.

Fill in `fetch_recent` once your key is approved: send the job-search GraphQL query
to https://api.upwork.com/graphql with the bearer token, and map each result into
`JobPosting` (see `jobhunter.schemas`). Until then, use JOB_SOURCE=fixture or add jobs
by hand with POST /jobs/manual.
"""

from jobhunter.schemas import JobPosting

UPWORK_GRAPHQL_URL = "https://api.upwork.com/graphql"


class UpworkApiSource:
    def __init__(self, access_token: str):
        self.access_token = access_token

    def fetch_recent(self) -> list[JobPosting]:
        raise NotImplementedError(
            "Upwork API source not wired yet: add your GraphQL job-search query here "
            "once your Upwork API key is approved. See module docstring."
        )
