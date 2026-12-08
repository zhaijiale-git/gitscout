from __future__ import annotations
from dataclasses import dataclass
import httpx


@dataclass(frozen=True)
class Repo:
    full_name: str
    url: str
    description: str
    stars: int
    language: str


class GitHubClient:
    def __init__(
        self,
        token: str = "",
        http: httpx.AsyncClient | None = None,
        *,
        base_url: str = "https://api.github.com",
        timeout: float = 20.0,
        search_per_page: int = 20,
    ) -> None:
        self.search_per_page = search_per_page
        headers = {"Accept": "application/vnd.github+json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        self._http = http or httpx.AsyncClient(
            base_url=base_url, headers=headers, timeout=timeout
        )
        if http is not None and token:
            self._http.headers["Authorization"] = f"Bearer {token}"

    async def search_recent_repos(self, keyword: str, *, since_date: str, min_stars: int) -> list[Repo]:
        q = f"{keyword} created:>{since_date} stars:>{min_stars}"
        r = await self._http.get(
            "/search/repositories",
            params={"q": q, "sort": "stars", "order": "desc", "per_page": self.search_per_page},
        )
        r.raise_for_status()
        return [
            Repo(
                it["full_name"],
                it["html_url"],
                it.get("description") or "",
                int(it.get("stargazers_count", 0)),
                it.get("language") or "",
            )
            for it in r.json().get("items", [])
        ]

    async def get_readme(self, owner: str, repo: str) -> str:
        r = await self._http.get(
            f"/repos/{owner}/{repo}/readme",
            headers={"Accept": "application/vnd.github.raw+json"},
        )
        r.raise_for_status()
        return r.text

    async def aclose(self) -> None:
        await self._http.aclose()
