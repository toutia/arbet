import asyncio
from collections import defaultdict
import re
from datetime import datetime, timedelta
import time
from utils import get_similar_key


class BwManager:

    def __init__(self, context, odds_store):
        self.context = context
        self.odds_store = odds_store
        self.plateform = "bw"
        self.base_link = "https://sports.bwin.fr/fr/sports"

        self.pages = []
        self.accepted_cookies = False
        self.monitors = 0

    async def monitor_element_changes(
        self, bet_identifier, odd_identifier, locator, check_interval=2
    ):

        previous_text = await locator.text_content()

        while True:
            # print(
            #     f"[{time.strftime('%H:%M:%S')}] Checking  {bet_identifier}: {odd_identifier} in {self.plateform}"
            # )
            current_text = await locator.text_content()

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
        await asyncio.sleep(5)
        matches = await page.locator("ms-event ms-event-detail").all()
        return matches

    async def accept_cookies(self, page):
        if self.accepted_cookies == False:
            await page.get_by_role("button", name="Autoriser tous les cookies").nth(0).click()
            self.accepted_cookies = True

    async def close_pop_up(self, page):
        await page.locator("fast-svg use").click()

    def get_bet_locators(self, page, bet):
        locators = []
        if bet == "1N2":
            try:
                buttons = (
                    page.locator("ms-option-panel")
                    .nth(0)
                    .locator("div.value.option-value")
                )
                for i in range(3):
                    locators.append(buttons.nth(i))
            except Exception:
                pass
        return locators

    async def get_opponents(self, page):
        return "_".join(page.url.split("/")[-1].split("-")[:-1]).strip().lower()

    def is_less_than(self, n_hours, day_str="", time_str=""):

        # handle live matches exclude for the moment
        if "LIVE" in time_str:
            return False

        now = datetime.now()

        # à 19h45  = 19:45 today
        hour, minute = time_str.split(":")
        if day_str == "Aujourd'hui":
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
                f"{day_str} {hour}:{minute}", "%d/%m/%Y %H:%M"
            )

        return target_time - now < timedelta(hours=n_hours)

    async def get_day_time(self, e):
        """
        e is a match locator
        """
        await asyncio.sleep(1)
        day_str=time_str=""
        day_time_div = e.locator("ms-prematch-timer")
        day_time = await day_time_div.inner_text()
        l = day_time.split()
        if len(l)==1:
            # today
            day_str, time_str = l[0].split('/')
        else:
            day_str, time_str= l

        return day_str, time_str

    async def get_bets(self, link):
        page = await self.context.new_page()
        await page.goto(self.base_link)
        await self.accept_cookies(page)
        page = await self.context.new_page()
        await page.goto(link)
        await self.accept_cookies(page)

        match_locators = await self.get_match_locators(page)
        print(
            f"[{time.strftime('%H:%M:%S')}] Got  {  len(match_locators) if match_locators else 0  } matches locators   in plateform {self.plateform}"
        )
        for e in match_locators:
            day_str, time_str = await self.get_day_time(e)
            print(
                f"[{time.strftime('%H:%M:%S')}] Got  { day_str } {time_str}  in {self.plateform}"
            )
            if self.is_less_than(
                48, day_str=day_str.strip(), time_str=time_str.strip()
            ):
               
                async with page.expect_navigation():
                    old_url = page.url
                    await e.click()
                    await page.wait_for_function(
                        "url => window.location.href !== url",
                        arg=old_url
                    )
                    match_url = page.url
                    print(match_url)
                    new_page = await self.context.new_page()
                    await new_page.goto(match_url)
                    await page.go_back()
                    await page.wait_for_function(
                        "url => window.location.href == url",
                        arg=old_url
                    )
                    await new_page.wait_for_load_state("load")

                    opponents = await self.get_opponents(new_page)

                    # to be enhanced
                    for bet_name in ["1N2"]:
                        bet_identifier = f"{opponents}_{bet_name}"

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
