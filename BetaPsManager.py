from datetime import datetime, timedelta

import time
import asyncio

from BetaManager import Manager
from utils import get_similar_key


class PsManager(Manager):

    def __init__(self, context, odds_store):
        super().__init__(context, odds_store)
        self.plateform = "ps"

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

    async def get_bets(self, link, matches):
        page = await self.context.new_page()
        await page.goto(link)
        await self.accept_cookies(page)
        match_locators = await self.get_match_locators(page)

        print(
            f"[{time.strftime('%H:%M:%S')}] Got  {  len(match_locators) if match_locators else 0  } matches locators   in plateform {self.plateform}"
        )

        for e in match_locators:

            # day_str, time_str = await self.get_day_time(e)

            # if self.is_less_than(
            #     48, day_str=day_str.strip(), time_str=time_str.strip()
            # ):
            async with self.context.expect_page() as new_page_info:
                await e.click(modifiers=["Control"])
                new_page = await new_page_info.value
                await new_page.wait_for_load_state("domcontentloaded")
                opponents = self.get_opponents(new_page)
                # self.matches[opponents] = new_page
                matched_opponents = get_similar_key(opponents, self.odds_store.data)
                if (matched_opponents in matches) or (len(matches) == 0):

                    # to be enhanced
                    for bet_name in self.bets:
                        print(bet_name)
                        bet_locators = self.get_bet_locators(new_page, bet_name)

                        for index, loc in enumerate(bet_locators):
                            odd_identifier = index
                            odd = await loc.text_content()

                            await self.odds_store.update(
                                matched_opponents,
                                bet_name,
                                int(odd_identifier),
                                float(odd.replace(",", ".")),
                                self.plateform,
                            )
                            asyncio.create_task(
                                self.monitor_element_changes(
                                    matched_opponents,
                                    bet_name,
                                    odd_identifier,
                                    loc,
                                    2,
                                )
                            )
                            print(
                                f"[{time.strftime('%H:%M:%S')}] Started Monitoring of   match : {opponents}== {matched_opponents } | bet : {bet_name}  | odd : {odd_identifier} in plateform {self.plateform}"
                            )
                else:
                    await new_page.close()
        await page.close()
