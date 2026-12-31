import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from urllib.parse import urljoin

from django.utils import timezone
from parsel import Selector

from .config import LeagueConfig, ScrapeOptions
from .dates import is_within_week, parse_iso_datetime, parse_match_date
from .fetcher import CamoufoxFetcher, Fetcher
from .markets import MARKET_EXTRACTORS, parse_odds

SCORE_PATTERN = re.compile(r'^(?P<home>\d{1,2})\s*[:\-]\s*(?P<away>\d{1,2})$')


@dataclass
class ScrapedMatch:
    match_id: str
    home_team: str
    away_team: str
    date: datetime
    league: str
    url: str
    odd_1: Decimal
    odds_draw: Decimal
    odd_2: Decimal
    location: str = 'Unknown'
    status: str = 'upcoming'
    home_score: int | None = None
    away_score: int | None = None
    over_2_5: Decimal = Decimal('0.00')
    under_2_5: Decimal = Decimal('0.00')
    extra_odds: dict = field(default_factory=dict)
    details_fetched: bool = True
    has_exact_time: bool = True


def parse_score(texts: list[str]) -> tuple[int, int] | tuple[None, None]:
    for text in texts:
        match = SCORE_PATTERN.match(text.strip())
        if match:
            return int(match.group('home')), int(match.group('away'))
    digits = [int(t.strip()) for t in texts if t.strip().isdigit() and len(t.strip()) <= 2]
    if len(digits) == 2:
        return digits[0], digits[1]
    return None, None


def extract_match_id(href: str) -> str:
    if '#' in href:
        fragment = href.split('#', 1)[1].strip('/')
        if fragment:
            return fragment
    return href.split('#', 1)[0].rstrip('/').split('/')[-1]


def _index_ld_json_events(sel: Selector) -> dict[str, dict]:
    events: dict[str, dict] = {}
    for raw in sel.css('script[type="application/ld+json"]::text').getall():
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            continue
        records = data if isinstance(data, list) else [data]
        for record in records:
            if not isinstance(record, dict):
                continue
            event_type = record.get('@type', '')
            if 'SportsEvent' not in event_type:
                continue
            url = record.get('url', '')
            if url:
                events[extract_match_id(url)] = record
    return events


def _extract_ld_location(record: dict) -> str:
    location = record.get('location')
    if isinstance(location, dict) and location.get('name'):
        return str(location['name']).strip()
    if isinstance(location, str) and location.strip():
        return location.strip()
    return ''


def _is_live_match(container: Selector, href: str) -> bool:
    return bool(
        container.css('p.result-live')
        or '/inplay-odds/' in href
        or container.css('.text-red-dark')
    )


def _extract_row_scores(
    container: Selector,
    link: Selector,
    raw_texts: list[str] | None = None,
) -> tuple[int, int] | tuple[None, None]:
    score_texts = (
        container.css('div.text-black-main::text').getall()
        or link.css('span.font-bold::text').getall()
        or (raw_texts or [])
    )
    return parse_score(score_texts)


def parse_detail_ld_json(html: str) -> str:
    if not html:
        return ''
    sel = Selector(text=html)
    for raw in sel.css('script[type="application/ld+json"]::text').getall():
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            continue
        records = data if isinstance(data, list) else [data]
        for record in records:
            if not isinstance(record, dict):
                continue
            loc = _extract_ld_location(record)
            if loc:
                return loc
    return ''


def parse_list_html(
    html: str,
    league: LeagueConfig,
    now: datetime | None = None,
    days: int = 7,
    mode: str = 'rolling',
) -> list[ScrapedMatch]:
    sel = Selector(text=html)
    events_by_id = _index_ld_json_events(sel)
    ref_now = now or timezone.now()
    seen_ids: set[str] = set()
    results: list[ScrapedMatch] = []

    for link in sel.css('a[href*="/football/h2h/"]'):
        href = link.attrib.get('href', '')
        if not href:
            continue
        match_id = extract_match_id(href)
        if not match_id or match_id in seen_ids:
            continue

        container = link.xpath('../..')
        teams = [t.strip() for t in container.css('a p::text').getall() if t.strip()][-2:]
        odds = parse_odds(container.css('ul li ::text').getall())
        if len(teams) != 2 or len(odds) < 3:
            continue

        event = events_by_id.get(match_id, {})
        match_dt = parse_iso_datetime(event.get('startDate', ''))
        is_live = _is_live_match(container, href)
        if match_dt is None or (not is_live and not is_within_week(match_dt, now=ref_now, days=days, mode=mode)):
            continue

        if is_live:
            home_score, away_score = _extract_row_scores(container, link)
            status = 'live'
        else:
            home_score, away_score = (
                _extract_row_scores(container, link) if match_dt <= ref_now else (None, None)
            )
            status = 'finished' if home_score is not None else 'upcoming'

        seen_ids.add(match_id)
        results.append(
            ScrapedMatch(
                match_id=match_id,
                home_team=teams[0],
                away_team=teams[1],
                date=match_dt,
                league=league.name,
                url=urljoin(league.url, href),
                odd_1=odds[0],
                odds_draw=odds[1],
                odd_2=odds[2],
                location=_extract_ld_location(event) or 'Unknown',
                status=status,
                home_score=home_score,
                away_score=away_score,
            )
        )
    return results


def parse_results_html(
    html: str,
    league: LeagueConfig,
    now: datetime | None = None,
) -> list[ScrapedMatch]:
    sel = Selector(text=html)
    events_by_id = _index_ld_json_events(sel)
    ref_now = now or timezone.now()
    seen_ids: set[str] = set()
    results: list[ScrapedMatch] = []

    for link in sel.css('a[href*="/football/h2h/"]'):
        href = link.attrib.get('href', '')
        if not href:
            continue
        match_id = extract_match_id(href)
        if not match_id or match_id in seen_ids:
            continue

        container = link.xpath('../..')
        raw_texts = [t.strip() for t in container.css('a p::text').getall() if t.strip()]
        teams = [t for t in raw_texts if not t.isdigit() and ':' not in t][-2:]
        odds = parse_odds(container.css('ul li ::text').getall())
        if len(teams) != 2 or len(odds) < 3:
            continue

        is_live = _is_live_match(container, href)
        home_score, away_score = _extract_row_scores(container, link, raw_texts)
        all_texts = [t.strip() for t in container.css('::text').getall() if t.strip()]
        if not is_live and home_score is None and 'Finished' not in all_texts and 'Zakończony' not in all_texts:
            continue

        event = events_by_id.get(match_id, {})
        match_dt = parse_iso_datetime(event.get('startDate', ''))
        has_exact_time = match_dt is not None
        if match_dt is None:
            heading = link.xpath('preceding::div[contains(@class, "text-black-main")][1]/text()').get('')
            match_dt = parse_match_date(f'{heading} 00:00', reference_now=ref_now)
            if match_dt is None:
                local_now = timezone.localtime(ref_now)
                match_dt = local_now.replace(hour=0, minute=0, second=0, microsecond=0)
        if not is_live and match_dt > ref_now:
            continue

        seen_ids.add(match_id)
        results.append(
            ScrapedMatch(
                match_id=match_id,
                home_team=teams[0],
                away_team=teams[1],
                date=match_dt,
                league=league.name,
                url=urljoin(league.results_url or league.url, href),
                odd_1=odds[0],
                odds_draw=odds[1],
                odd_2=odds[2],
                location=_extract_ld_location(event) or 'Unknown',
                status='live' if is_live else 'finished',
                home_score=home_score,
                away_score=away_score,
                details_fetched=False,
                has_exact_time=has_exact_time,
            )
        )
    return results


def _existing_populated_match_ids(match_ids: list[str], markets: list[str]) -> set[str]:
    if not match_ids:
        return set()
    from games.models import Match

    needs_ou = 'over_under_2_5' in markets
    extra_keys = [m for m in markets if m != 'over_under_2_5']
    populated: set[str] = set()
    qs = Match.objects.filter(match_id__in=match_ids).select_related('details')
    for match in qs:
        if not match.location or match.location == 'Unknown':
            continue
        details = getattr(match, 'details', None)
        if details is None:
            continue
        if needs_ou and (details.over_2_5 <= 0 or details.under_2_5 <= 0):
            continue
        if any(k not in (details.extra_odds or {}) for k in extra_keys):
            continue
        populated.add(match.match_id)
    return populated


def _scrape_results(
    active_fetcher: Fetcher,
    league: LeagueConfig,
    max_pages: int,
) -> list[ScrapedMatch]:
    all_results: list[ScrapedMatch] = []
    seen_ids: set[str] = set()
    base_url = (league.results_url or league.url).rstrip('/') + '/'
    for page_num in range(1, max_pages + 1):
        page_url = base_url if page_num == 1 else f'{base_url}#/page/{page_num}/'
        html = active_fetcher.fetch_list_html(page_url)
        page_matches = parse_results_html(html, league=league)
        new_matches = [m for m in page_matches if m.match_id not in seen_ids]
        if not new_matches:
            break
        seen_ids.update(m.match_id for m in new_matches)
        all_results.extend(new_matches)
    return all_results


def _scrape_fixtures(
    active_fetcher: Fetcher,
    league: LeagueConfig,
    options: ScrapeOptions,
    extractors: list,
) -> list[ScrapedMatch]:
    list_html = active_fetcher.fetch_list_html(league.url)
    matches = parse_list_html(list_html, league=league, days=options.days, mode=options.week_mode)
    skip_ids: set[str] = set()
    if not options.refresh_details:
        skip_ids = _existing_populated_match_ids([m.match_id for m in matches], options.markets)

    for item in matches:
        if item.match_id in skip_ids:
            item.details_fetched = False
            continue
        detail_html, markets = active_fetcher.fetch_detail(item.url, extractors)
        item.location = parse_detail_ld_json(detail_html) or item.location or 'Unknown'
        if 'over_2_5' in markets:
            item.over_2_5 = markets.pop('over_2_5')
        if 'under_2_5' in markets:
            item.under_2_5 = markets.pop('under_2_5')
        if markets:
            item.extra_odds.update(markets)
    return matches


def _merge_fixtures_and_results(
    fixtures: list[ScrapedMatch],
    results: list[ScrapedMatch],
) -> list[ScrapedMatch]:
    merged: dict[str, ScrapedMatch] = {m.match_id: m for m in fixtures}
    for res in results:
        existing = merged.get(res.match_id)
        if existing is not None:
            if not res.has_exact_time and existing.has_exact_time:
                res.date = existing.date
                res.has_exact_time = True
            if existing.details_fetched:
                res.location = existing.location
                res.over_2_5 = existing.over_2_5
                res.under_2_5 = existing.under_2_5
                res.extra_odds = dict(existing.extra_odds)
                res.details_fetched = True
        merged[res.match_id] = res
    return list(merged.values())


def run_scrape(options: ScrapeOptions, fetcher: Fetcher | None = None) -> list[ScrapedMatch]:
    league = options.resolve_league()
    extractors = [MARKET_EXTRACTORS[k] for k in options.markets if k in MARKET_EXTRACTORS]

    def _execute(active_fetcher: Fetcher) -> list[ScrapedMatch]:
        if options.mode == 'results':
            return _scrape_results(active_fetcher, league, options.max_pages)
        if options.mode == 'both':
            fixtures = _scrape_fixtures(active_fetcher, league, options, extractors)
            results = _scrape_results(active_fetcher, league, options.max_pages)
            return _merge_fixtures_and_results(fixtures, results)
        return _scrape_fixtures(active_fetcher, league, options, extractors)

    if fetcher is not None:
        return _execute(fetcher)
    with CamoufoxFetcher(headless=options.headless) as camoufox_fetcher:
        return _execute(camoufox_fetcher)
