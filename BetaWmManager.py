import asyncio
from collections import defaultdict
import re
from datetime import datetime, timedelta
import time
from BetaManager import Manager
from utils import get_similar_key, type_like_human


class WmManager(Manager):

    def __init__(self, context, odds_store, browser_manager):
        super().__init__(context, odds_store, browser_manager)
        self.plateform = "wm"
        self.base_link = "https://www.winamax.fr/"

    async def get_match_locators(self, page):

        matches = await page.locator("div[data-testid^='match-card-']").all()
        return matches

    async def accept_cookies(self, page):
        await asyncio.sleep(3)
        if self.accepted_cookies == False:
            await page.get_by_role("button", name="Tout refuser").click()
            self.accepted_cookies = True

    async def close_pop_up(self, page):
        await page.get_by_role("button", name="Fermer").click()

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

    async def connect(self, page):

        connection_button = page.get_by_role("link", name="Se connecter")
        await connection_button.click()

        iframe = page.frame(name="login")  #

        await asyncio.sleep(1)

        email = iframe.locator('input[placeholder="Email ou numéro de mobile"]')

        await email.click()
        await asyncio.sleep(1)
        await type_like_human(page, self.credentials["email"])
        # await email.fill(self.credentials["email"])
        await asyncio.sleep(1)

        password = iframe.locator('input[placeholder="Mot de passe"]')
        await asyncio.sleep(1)

        await password.click()
        await asyncio.sleep(1)
        await password.fill(self.credentials["password"])
        await asyncio.sleep(1)
        # Locate the button inside the iframe's content
        signin_button = iframe.locator("button")

        # Wait for the button to be visible and then click it
        await signin_button.click()

        connection_button = iframe.get_by_role("button", name="Se connecter")

        await connection_button.click()

        birth = iframe.locator('input[placeholder="JJ"]')
        await birth.fill("20051990")

        await asyncio.sleep(2)

        connection_button = iframe.get_by_role("button", name="Se connecter")
        await connection_button.click()

    async def get_bets(self, link, matches, sport):

        page_1 = await self.context.new_page()
        await page_1.goto(self.base_link)
        await self.accept_cookies(page_1)
        page = await self.context.new_page()
        await page.goto(link)
        await self.close_pop_up(page)
        await self.accept_cookies(page)

        match_locators = await self.get_match_locators(page)
        await self.connect(page)
        # print(
        #     f"[{time.strftime('%H:%M:%S')}] Got  {  len(match_locators) if match_locators else 0  } matches locators   in plateform {self.plateform}"
        # )
        # for e in match_locators:
        #     # day_str, time_str = await self.get_day_time(e)
        #     # print(
        #     #     f"[{time.strftime('%H:%M:%S')}] Got  { day_str } {time_str}  in {self.plateform}"
        #     # )
        #     # if self.is_less_than(
        #     #     48, day_str=day_str.strip(), time_str=time_str.strip()
        #     # ):
        #     async with self.context.expect_page() as new_page_info:

        #         await e.click(modifiers=["Control"])
        #         new_page = await new_page_info.value
        #         await new_page.wait_for_load_state("load")
        #         await self.close_pop_up(new_page)
        #         opponents = await self.get_opponents(new_page)
        #         matched_opponents = get_similar_key(opponents, self.odds_store.data)
        #         if (matched_opponents in matches) or (len(matches) == 0):
        #             self.pages[matched_opponents] = new_page
        #             # to be enhanced
        #             for bet_name in self.bets:
        #                 print(bet_name)
        #                 bet_locators = self.get_bet_locators(sport, new_page, bet_name)

        #                 for index, loc in enumerate(bet_locators):
        #                     odd_identifier = index
        #                     odd = await loc.text_content()

        #                     await self.odds_store.update(
        #                         matched_opponents,
        #                         bet_name,
        #                         int(odd_identifier),
        #                         float(odd.replace(",", ".")),
        #                         self.plateform,
        #                     )
        #                     self.locators[matched_opponents][bet_name][
        #                         odd_identifier
        #                     ] = loc
        #                     self.fire_and_log(
        #                         self.monitor_element_changes(
        #                             matched_opponents,
        #                             bet_name,
        #                             odd_identifier,
        #                             loc,
        #                             2,
        #                         )
        #                     )
        #                     print(
        #                         f"[{time.strftime('%H:%M:%S')}] Started Monitoring of   match : {opponents}== {matched_opponents } | bet : {bet_name}  | odd : {odd_identifier} in plateform {self.plateform}"
        #                     )
        #         else:
        #             await new_page.close()
        # await page.close()
        # await page_1.close()

    async def place_bet(self, matched_opponents, bet_name, odd_identifier, stake):
        # clean
        page = self.pages[matched_opponents]
        main_div = page.locator("div[data-testid='sticky']")
        delete_button = main_div.locator("svg").nth(0)
        await delete_button.click()
        # click on odd
        await self.locators[matched_opponents][bet_name][odd_identifier].click()

        # fill stake
        currency_input = main_div.locator("input").nth(0)
        stake = str(stake).replace(".", ",")
        await currency_input.type(stake, delay=100)
        await page.keyboard.press("Tab")

        bet_button = main_div.locator("button")
        await bet_button.click()
