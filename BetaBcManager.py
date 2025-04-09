from datetime import datetime, timedelta

import time
import asyncio

from BetaManager import Manager
from utils import get_similar_key


class BcManager(Manager):

    def __init__(self, context, odds_store):
        super().__init__(context, odds_store)
        self.plateform = "bc"

    async def get_match_locators(self, page):

        return await page.locator("sports-events-event-card").locator(".event").all()

    async def accept_cookies(self, page):
        if self.accepted_cookies == False:
            await page.get_by_text("Continuer sans accepter").click()
            self.accepted_cookies = True

    def get_bet_locators(self, page, bet):
        locators = []
        if bet == "1N2":
            try:
                buttons = (
                    page.locator("sports-markets-single-market")
                    .nth(0)
                    .locator("button.is-odd")
                )
                for i in range(3):
                    locators.append(buttons.nth(i).locator("span.btn_label").nth(1))
            except Exception:
                pass
        return locators

    def get_opponents(self, page):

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
                f"{day_str}/2025 {hour}:{minute}", "%d/%m/%Y %H:%M"
            )

        print(target_time)

        return target_time - now < timedelta(hours=n_hours)

    async def get_day_time(self, e):
        day_str = time_str = "LIVE"
        try:
            ancestor = e.locator("xpath=ancestor::*[contains(@class, 'groupEvents')]")
            ancestor_header = ancestor.locator(".groupEvents_head")
            day_str = await ancestor_header.inner_text()
            print("day ", day_str)
        except Exception as e:
            print("Failed to find day_str:", e)
        try:
            time_str_div = e.locator(".scoreboard_hour")
            time_str = await time_str_div.inner_text()
        except Exception as e:
            pass

        print(day_str, time_str)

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
