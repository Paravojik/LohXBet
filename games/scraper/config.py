from dataclasses import dataclass, field


@dataclass(frozen=True)
class LeagueConfig:
    slug: str
    name: str
    url: str
    results_url: str = ''
    sport: str = 'football'


LEAGUES: dict[str, LeagueConfig] = {
    'premier-league': LeagueConfig(
        slug='premier-league',
        name='Premier League',
        url='https://www.oddsportal.com/football/england/premier-league/',
        results_url='https://www.oddsportal.com/football/england/premier-league/results/',
        sport='football',
    ),
}


@dataclass
class ScrapeOptions:
    league: str = 'premier-league'
    url: str | None = None
    days: int = 7
    week_mode: str = 'rolling'
    mode: str = 'fixtures'
    max_pages: int = 1
    markets: list[str] = field(default_factory=lambda: ['over_under_2_5'])
    headless: bool = True
    dry_run: bool = False
    loop: bool = False
    interval: float = 1.0
    refresh_details: bool = False

    def resolve_league(self) -> LeagueConfig:
        if self.league in LEAGUES:
            base = LEAGUES[self.league]
            return LeagueConfig(
                slug=base.slug,
                name=base.name,
                url=self.url or base.url,
                results_url=base.results_url or (f"{(self.url or base.url).rstrip('/')}/results/"),
                sport=base.sport,
            )
        if not self.url:
            raise ValueError(
                f"Unknown league '{self.league}'. Provide --url or choose from: {', '.join(LEAGUES)}"
            )
        return LeagueConfig(
            slug=self.league,
            name=self.league,
            url=self.url,
            results_url=f"{self.url.rstrip('/')}/results/",
        )
