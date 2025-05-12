import asyncio
from collections import defaultdict
import re
from datetime import datetime, timedelta
import time
from BetaManager import Manager
from utils import get_similar_key, type_like_human

import json
import random


def weighted_pick(order, weights=[0.75, 0.2, 0.05]):
    return random.choices(order, weights=weights, k=1)[0]


def combine_and_predict(matches, predicts, n_2=5, n_3=3, n_4=2):
    results = []
    bet_name = "1N2"

    def create_groups(group_size, count):
        for _ in range(count):
            group = [random.choice(matches) for _ in range(group_size)]
            group_result = []
            for match in group:

                prediction_order = predicts.get(match)
                if not prediction_order:
                    continue  # skip if missing prediction
                picked = weighted_pick(prediction_order)
                group_result.append((match, bet_name, picked))
            results.append(group_result)

    def create_groups(group_size, count):
        for _ in range(count):
            # Sample unique matches for this group (with replacement across groups)
            if len(matches) < group_size:
                continue  # skip if not enough matches for unique group
            group = random.sample(matches, group_size)
            group_result = []
            for match in group:
                prediction_order = predicts.get(match)
                if not prediction_order:
                    continue  # skip match if no prediction found
                picked = weighted_pick(prediction_order)
                group_result.append((match, bet_name, picked))
            results.append(group_result)

    create_groups(2, n_2)
    create_groups(3, n_3)
    create_groups(4, n_4)

    return results


class FbManager(Manager):

    def __init__(self, context, odds_store, browser_manager):
        super().__init__(context, odds_store, browser_manager)
        self.plateform = "fb"
        self.matches = []

    async def get_match_locators(self, page):

        all_divs = await page.locator("div.schema > div").all()
        # Get the indexes of the first two div.heading elements

        found = False
        matches = []
        for i, el in enumerate(all_divs):
            if "heading" in (await el.get_attribute("class") or ""):
                found = True
                continue
            if "heading" in (await el.get_attribute("class") or "") and found:
                break
            if "adContainer" in (await el.get_attribute("class") or ""):
                break
            matches.append(el)

        return matches

    async def get_bets(self, link, matches, sport):

        page = await self.context.new_page()
        await page.goto(link)

        try:
            await page.get_by_role("button", name="Autoriser").click(timeout=2000)

        except Exception as e:
            pass

        match_locators = await self.get_match_locators(page)
        found = 0
        self.log(
            f"Got  {  len(match_locators) if match_locators else 0  } matches in {link} : looking for {matches}"
        )

        for e in match_locators:
            # second div contains the opponents hme and away
            opponents = await e.locator("> div").nth(1).inner_text()
            home, away, date = opponents.split("\n")
            probabilities = await e.locator("> div").nth(2).inner_text()
            probabilities = [probabilities[:2], probabilities[2:4], probabilities[4:]]
            sorted_indices = [
                i
                for i, _ in sorted(
                    enumerate(probabilities), key=lambda x: x[1], reverse=True
                )
            ]

            self.browser_manager.predicts.update(
                {f"{home}_{away}": {"1N2": probabilities}}
            )

        # bet_name = "1N2"
        # matches = list(self.browser_manager.odds_store.data.keys())
        # results = combine_and_predict(matches, predicts, n_2=8, n_3=6, n_4=3)

        # for e in results:
        #     print(e)
