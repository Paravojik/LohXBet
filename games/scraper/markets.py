from decimal import Decimal, InvalidOperation
from typing import Protocol


def parse_odds(values: list[str]) -> list[Decimal]:
    odds = []
    for value in values:
        try:
            odds.append(Decimal(value.strip().replace(',', '.')))
        except (InvalidOperation, AttributeError):
            continue
    return odds


class MarketExtractor(Protocol):
    name: str

    def extract(self, page) -> dict: ...


class OverUnder25Extractor:
    name = 'over_under_2_5'

    def extract(self, page) -> dict:
        page.get_by_text('Over/Under', exact=True).click()
        page.wait_for_timeout(500)
        row = page.get_by_text('Over/Under +2.5', exact=True).first.locator('xpath=ancestor::tr')
        values = parse_odds(row.locator('td').all_inner_texts())
        if len(values) < 2:
            return {}
        return {'over_2_5': values[0], 'under_2_5': values[1]}


MARKET_EXTRACTORS: dict[str, MarketExtractor] = {
    'over_under_2_5': OverUnder25Extractor(),
}
