from datetime import datetime, timedelta

import time
import asyncio

from BetaManager import Manager
from utils import get_similar_key


class BwManager(Manager):

    def __init__(self, context, odds_store):
        super().__init__(context, odds_store)
        self.plateform = "bw"

    async def get_match_locators(self, page):
        await asyncio.sleep(5)
        matches = await page.locator("ms-event ms-event-detail").all()
        return matches

    async def accept_cookies(self, page):
        if self.accepted_cookies == False:
            await page.get_by_role("button", name="Autoriser tous les cookies").nth(
                0
            ).click()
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

        when the match approches it is writing  : commence dans  20 minutes TODO
        """
        await asyncio.sleep(1)
        day_str = time_str = ""
        day_time_div = e.locator("ms-prematch-timer")
        day_time = await day_time_div.inner_text()
        l = day_time.split()
        if len(l) == 1:
            # today
            day_str, time_str = l[0].split("/")
        elif "Commence" in day_time:

            day_str = "Aujourd'hui"
            time_str = "20:00"
        elif len(l) == 2:
            day_str, time_str = l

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
            async with page.expect_navigation():
                old_url = page.url
                await e.click()
                await page.wait_for_function(
                    "url => window.location.href !== url", arg=old_url
                )
                match_url = page.url
                print(match_url)
                new_page = await self.context.new_page()
                await new_page.goto(match_url)
                await page.go_back()
                await page.wait_for_function(
                    "url => window.location.href == url", arg=old_url
                )
                await new_page.wait_for_load_state("load")

                opponents = await self.get_opponents(new_page)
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
