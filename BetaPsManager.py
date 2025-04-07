from collections import defaultdict

from datetime import datetime, timedelta
import threading
import time
import asyncio
from playwright.async_api import async_playwright
from utils import get_similar_key


class PsManager:

    def __init__(self, context, odds_store):
        self.context = context
        self.odds_store = odds_store
        self.plateform = "ps"
        self.base_link = "https://www.enligne.parionssport.fdj.fr/"
        self.accepted_cookies = False
        self.monitors = 0

    async def monitor_element_changes(
        self, bet_identifier, odd_identifier, locator, check_interval=2
    ):

        previous_text = await locator.text_content()

        while True:

            current_text = await locator.text_content()
            # print(
            #     f"[{time.strftime('%H:%M:%S')}] Checking  {bet_identifier}: {odd_identifier} in {self.plateform}"
            # )
            if current_text != previous_text:
                print(
                    f"[{time.strftime('%H:%M:%S')}] Element changed {bet_identifier}:{odd_identifier} ################{self.plateform}############{previous_text} --- {current_text}"
                )
                # with giveninformation updated central store for bets

                await self.odds_store.update(
                    bet_identifier,
                    int(odd_identifier),
                    float(current_text.replace(",", ".")),
                    self.plateform,
                )
                bet_data = self.odds_store.data.get(bet_identifier)
                print(f"🎯 Bet ID: {bet_identifier} ")
                print(
                    f"  ⏱ Last Updated: {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(bet_data.last_updated))}"
                )
                print("  🧾 Outcomes:")
                inv_sum = 0
                for outcome_name, outcome in bet_data.outcomes.items():
                    inv_sum += 1 / outcome.odd
                    print(
                        f"    - {outcome_name:20} ➤  Odd: {outcome.odd:.2f}  |  Platform: {outcome.platform}"
                    )
                if inv_sum < 1:
                    print("  💰 Arbitrage Opportunity FOUND! 🚀")
                else:
                    print("  ⚖️  No Arbitrage")
                print("-" * 40)
                previous_text = current_text

            await asyncio.sleep(check_interval)

    async def get_match_locators(self, page):

        return (
            await page.locator(".psel-event__link")
            .filter(has_not_text="Vainqueur")
            .filter(has_not_text="matchs)")
            .all()
        )

    async def accept_cookies(self, page):
        if self.accepted_cookies == False:
            await page.get_by_text("Continuer sans accepter").click()
            self.accepted_cookies = True

    def get_bet_locators(self, page, bet):
        my_map = {
            "1N2": [
                lambda: page.locator("div.psel-market-card")
                .nth(0)
                .get_by_role("button")
                .nth(1),
                lambda: page.locator("div.psel-market-card")
                .nth(0)
                .get_by_role("button")
                .nth(2),  # can be clicked and also we get it is text (odd)
                lambda: page.locator("div.psel-market-card")
                .nth(0)
                .get_by_role("button")
                .nth(3),
            ],
        }
        locators = []
        for l in my_map[bet]:
            try:
                locator = l()
                locators.append(locator)
            except Exception as e:
                pass

        return locators

    def get_opponents(self, page):

        return "_".join(page.url.split("/")[-1].split("-vs-")).strip().lower()

    def is_less_than(self, n_hours, day_str="", time_str=""):
        # handle live matches exclude for the moment
        if "LIVE" in time_str:
            return False

        now = datetime.now()

        # à 19h45  = 19:45 today
        hour, minute = time_str.split("h")
        if day_str == "":
            target_time = now.replace(
                hour=int(hour), minute=int(minute), second=0, microsecond=0
            )
        elif day_str == "Demain":
            target_time = (now + timedelta(days=1)).replace(
                hour=int(hour), minute=int(minute), second=0, microsecond=0
            )
        else:
            day_str = day_str.split()[-1]
            target_time = datetime.strptime(
                f"{day_str}/2025 {hour}:{minute}", "%d/%m/%Y %H:%M"
            )

        return target_time - now < timedelta(hours=n_hours)

    async def get_day_time(self, e):
        day_time_div = e.locator("time")
        day_str = time_str = "LIVE"
        if day_time_div:
            day_str_time_str = await day_time_div.text_content()
            try:
                # Aujourd'hui ? exemple A 19h
                day_str, time_str = day_str_time_str.split("À")
            except Exception as e:
                # pas Aujourdhui exemple Demain a 91h 45
                day_str, time_str = day_str_time_str.split("à")

        return day_str, time_str

    async def get_bets(self, link):
        page = await self.context.new_page()
        await page.goto(self.base_link)
        await self.accept_cookies(page)
        page = await self.context.new_page()
        await page.goto(link)
        match_locators = await self.get_match_locators(page)

        print(
            f"[{time.strftime('%H:%M:%S')}] Got  {  len(match_locators) if match_locators else 0  } matches locators   in plateform {self.plateform}"
        )
        for e in match_locators:

            day_str, time_str = await self.get_day_time(e)

            if self.is_less_than(
                48, day_str=day_str.strip(), time_str=time_str.strip()
            ):
                async with self.context.expect_page() as new_page_info:
                    await e.click(modifiers=["Control"])
                    new_page = await new_page_info.value
                    await new_page.wait_for_load_state("domcontentloaded")
                    opponents = self.get_opponents(new_page)
                    # self.matches[opponents] = new_page

                    # to be enhanced
                    for bet_name in ["1N2"]:
                        bet_identifier = f"{opponents}_{bet_name}"

                        print(bet_name)
                        bet_locators = self.get_bet_locators(new_page, bet_name)

                        for index, loc in enumerate(bet_locators):
                            odd_identifier = index
                            odd = await loc.text_content()
                            matched_key = get_similar_key(
                                bet_identifier, self.odds_store.data
                            )
                            print("matched", matched_key)
                            await self.odds_store.update(
                                matched_key,
                                int(odd_identifier),
                                float(odd.replace(",", ".")),
                                self.plateform,
                            )
                            asyncio.create_task(
                                self.monitor_element_changes(
                                    matched_key, odd_identifier, loc, 2
                                )
                            )
                            print(
                                f"[{time.strftime('%H:%M:%S')}] Started Monitoring of  {bet_identifier}== {matched_key}: {odd_identifier} in plateform {self.plateform}"
                            )
