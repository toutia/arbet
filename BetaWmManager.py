import asyncio
from collections import defaultdict
import re
from datetime import datetime, timedelta
import time
from utils import get_similar_key


class WmManager:

    def __init__(self, context, odds_store):
        self.context = context
        self.odds_store = odds_store
        self.plateform = "wm"
        self.base_link = "https://www.winamax.fr/"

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

        matches = await page.locator("div[data-testid^='match-card-']").all()
        return matches[:-1]

    async def accept_cookies(self, page):
        if self.accepted_cookies == False:
            await page.get_by_role("button", name="Tout accepter").nth(0).click()
            self.accepted_cookies = True

    async def close_pop_up(self, page):
        await page.get_by_role("button", name="Fermer").click()

    def get_bet_locators(self, page, bet):
        my_map = {
            "1N2": [
                lambda: page.locator("div[role='grid'] > div > div")
                .nth(0)
                .locator("span")
                .nth(1),
                lambda: page.locator("div[role='grid'] > div > div")
                .nth(0)
                .locator("span")
                .nth(2),  # can be clicked and also we get it is text (odd)
                lambda: page.locator("div[role='grid'] > div > div")
                .nth(0)
                .locator("span")
                .nth(3),
            ],
        }
        locators = []
        for l in my_map[bet]:
            try:
                locator = l()
                locators.append(locator)
            except Exception as e:
                print("here", e)
                pass
        return locators

    async def get_opponents(self, page):
        await asyncio.sleep(3)
        page_title = await page.title()
        text = "_".join(page_title.split("|")[0].split("-")).strip().lower()
        return re.sub(r"\s+", "", text)

    def is_less_than(self, n_hours, day_str="", time_str=""):

        # handle live matches exclude for the moment
        if "MT" in time_str:
            return False
        # French weekday mapping to English
        french_weekdays = {
            "Lun.": 0,
            "Mar.": 1,
            "Mer.": 2,
            "Jeu.": 3,
            "Ven.": 4,
            "Sam.": 5,
            "Dim.": 6,
        }
        french_months = {
            "Janv.": "Jan",
            "Févr.": "Feb",
            "Mars": "Mar",
            "Avr.": "Apr",
            "Mai": "May",
            "Juin": "Jun",
            "Juil.": "Jul",
            "Août": "Aug",
            "Sept.": "Sep",
            "Oct.": "Oct",
            "Nov.": "Nov",
            "Déc.": "Dec",
        }
        now = datetime.now()

        # à 19h45  = 19:45 today
        hour, minute = time_str.split(":")
        if day_str == "":
            target_time = now.replace(
                hour=int(hour), minute=int(minute), second=0, microsecond=0
            )
        elif day_str == "Demain":
            target_time = (now + timedelta(days=1)).replace(
                hour=int(hour), minute=int(minute), second=0, microsecond=0
            )
        elif day_str in french_weekdays:
            today = datetime.today()
            target_weekday = french_weekdays[
                day_str
            ]  # Convert to weekday number (Monday = 0, ..., Sunday = 6)
            days_ahead = (
                target_weekday - today.weekday()
            ) % 7  # Days until pevious occurrence

            # If today is the same as the target weekday, move to next week
            if days_ahead == 0:
                days_ahead = 7

            next_date = today + timedelta(days=days_ahead)
            day_str = next_date.strftime("%d/%m/%Y")
            target_time = datetime.strptime(
                f"{day_str}  {hour}:{minute}", "%d/%m/%Y %H:%M"
            )
        else:
            # Replace French month names with English equivalents
            for fr, en in french_months.items():
                day_str = day_str.replace(fr, en)
            target_time = datetime.strptime(
                f"{day_str} 2025 {hour}:{minute}", "%d %b %Y %H:%M"
            )

        return target_time - now < timedelta(hours=n_hours)

    async def get_day_time(self, e):
        """
        e is a match locator
        """
        time_div = e.locator("//div[contains(text(), ':')]").first
        time_str = await time_div.inner_text()

        day_str = await time_div.evaluate(
            """
                el => el.parentElement && el.parentElement.children.length > 0 
                    ? el.parentElement.children[0].innerText 
                    : null
            """
        )
        if day_str is None or day_str == time_str:
            day_str = ""

        return day_str, time_str

    async def get_bets(self, link):
        page = await self.context.new_page()
        await page.goto(self.base_link)
        await self.accept_cookies(page)
        page = await self.context.new_page()
        await page.goto(link)
        await self.close_pop_up(page)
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
                async with self.context.expect_page() as new_page_info:

                    await e.click(modifiers=["Control"])
                    new_page = await new_page_info.value
                    await new_page.wait_for_load_state("load")

                    opponents = await self.get_opponents(new_page)

                    await self.close_pop_up(new_page)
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
