from datetime import datetime, timedelta

import time
import asyncio

from BetaManager import Manager
from utils import get_similar_key


class PiManager(Manager):

    def __init__(self, context, odds_store, browser_manager):
        super().__init__(context, odds_store, browser_manager)
        self.plateform = "pi"

    async def get_match_locators(self, page):
        await asyncio.sleep(5)
        matches = await page.locator(
            'div[class^="row"]:has(div[class^="matchupDate-tnomIYorwa"])'
        ).all()
        return matches

    async def accept_cookies(self, page):
        if self.accepted_cookies == False:
            await page.get_by_role("button", name="Tout Accepter").nth(0).click()
            self.accepted_cookies = True

    # async def close_pop_up(self, page):
    #     await page.get_by_role("button", name="Fermer").click()

    def get_bet_locators(self, page, bet):
        locators = []
        if bet == "1N2":
            try:
                buttons = (
                    page.locator('div[class^="marketGroup"]')
                    .nth(0)
                    .locator("button span:nth-child(2)[class^='price']")
                )
                for i in range(3):
                    locators.append(buttons.nth(i))
            except Exception:
                pass
        return locators

    def get_opponents(self, page):
        return "_".join(page.url.split("/")[-3].split("-vs-")).strip().lower()

    def is_less_than(self, n_hours, day_str="", time_str=""):

        # handle live matches exclude for the moment
        if "LIVE" in time_str:
            return False

        now = datetime.now()

        # à 19h45  = 19:45 today
        hour, minute = time_str.split(":")
        if day_str == "AUJOURD'HUI":
            target_time = now.replace(
                hour=int(hour), minute=int(minute), second=0, microsecond=0
            )
        elif day_str == "DEMAIN":
            target_time = (now + timedelta(days=1)).replace(
                hour=int(hour), minute=int(minute), second=0, microsecond=0
            )
        else:

            target_time = datetime.strptime(
                f"{day_str} {hour}:{minute}", "%d %m %Y %H:%M"
            )

        print(target_time)

        return target_time - now < timedelta(hours=n_hours)

    async def get_day_time(self, e):
        """
        e is a match locator
        """
        day_str = time_str = ""
        time_div = e.locator("div.matchupDate-tnomIYorwa")
        time_str = await time_div.inner_text()
        day_div = e.locator(
            'xpath=preceding-sibling::*[@data-test-id="Events.DateBar"][1]'
        )

        day_div_content = await day_div.inner_text()
        day_div_content = day_div_content.split()
        if "AUJOURD'HUI" in day_div_content or "DEMAIN" in day_div_content:
            day_str = day_div_content[0]
        else:
            day_str = " ".join(day_div_content[1:])
            print(day_str)
            french_months = {
                "Janv.": "01",
                "Févr.": "02",
                "Mars": "03",
                "Avr.": "04",
                "Mai": "05",
                "Juin": "06",
                "Juil.": "07",
                "Août": "08",
                "Sept.": "09",
                "Oct.": "10",
                "Nov.": "11",
                "Déc.": "12",
            }

            for fr, num in french_months.items():
                day_str = day_str.replace(fr.upper(), num)

        return day_str, time_str

    async def get_bets(self, link, matches):

        page = await self.context.new_page()
        await page.goto(link)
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
                e = e.locator('div[class^="metadata"]')
                await e.click(modifiers=["Control"])
                new_page = await new_page_info.value
                await new_page.wait_for_load_state("load")
                opponents = self.get_opponents(new_page)
                # self.matches[opponents] = new_page
                matched_opponents = get_similar_key(opponents, self.odds_store.data)
                if (matched_opponents in matches) or (len(matches) == 0):
                    self.pages[matched_opponents] = new_page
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
                            self.locators[matched_opponents][bet_name][
                                odd_identifier
                            ] = loc
                            self.fire_and_log(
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
