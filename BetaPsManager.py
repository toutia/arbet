from datetime import datetime, timedelta

import json
import time
import asyncio

from BetaManager import Manager
from utils import get_similar_key


class PsManager(Manager):

    def __init__(self, context, odds_store, browser_manager):
        super().__init__(context, odds_store, browser_manager)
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

    async def connect(self, page):

        connection_button = page.locator('button[pselautotestid="header_auth_btn"]')
        await connection_button.click()
        email = page.locator('input[name="email"]')
        await email.click()
        await email.type(self.credentials["email"], delay=100)
        await page.keyboard.press("Tab")

        await page.keyboard.press("Tab")

        await page.keyboard.press("Tab")

        await page.keyboard.type(self.credentials["password"], delay=200)
        await page.keyboard.press("Tab")

        await page.keyboard.press("Tab")
        await page.keyboard.type("20051990", delay=100)
        await page.keyboard.press("Tab")

        await page.keyboard.press("Enter")
        #  has_text=re.compile("parier", re.IGNORECASE)
        await page.get_by_text("Non, merci").click()

        try:

            await page.get_by_role("button", name="Continuer").click(timeout=1000)
        except Exception as e:
            print(e)

        self.is_connected = True

    async def get_bets(self, link, matches, sport):
        page = await self.context.new_page()
        await page.goto(link)
        await self.accept_cookies(page)
        match_locators = await self.get_match_locators(page)
        if not self.is_connected:
            await self.connect(page)
        self.browser_manager.balances[self.plateform] = await self.get_balance(page)
        print(
            f"[{time.strftime('%H:%M:%S')}] Got  {  len(match_locators) if match_locators else 0  } matches locators   in plateform {self.plateform}"
        )
        found = 0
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
                if matched_opponents in matches:

                    self.pages[matched_opponents] = new_page
                    # to be enhanced
                    for bet_name in self.bets:
                        print(bet_name)
                        bet_locators = self.get_bet_locators(sport, new_page, bet_name)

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
                                    matched_opponents, bet_name, odd_identifier, loc
                                )
                            )
                            print(
                                f"[{time.strftime('%H:%M:%S')}] Started Monitoring of   match : {opponents}== {matched_opponents } | bet : {bet_name}  | odd : {odd_identifier} in plateform {self.plateform}"
                            )

                    found += 1
                    if found == len(matches):
                        break
                else:
                    await new_page.close()
        await page.close()

    async def place_bet(self, matched_opponents, bet_name, odd_identifier, stake):
        # clean
        page = self.pages[matched_opponents]
        delete_all = page.locator("span.icon-psel-bin").nth(0)
        await delete_all.click()
        # click on odd
        await self.locators[matched_opponents][bet_name][odd_identifier].click()

        # fill stake
        currency_input = page.locator("input[placeholder='Mise']").nth(0)
        stake = str(stake).replace(".", ",")

        await currency_input.type(stake, delay=100)
        await page.keyboard.press("Tab")

        bet_button = page.locator("button.wcart-toBetButton")

        if await self.check_availability(
            bet_button, matched_opponents, bet_name, odd_identifier, name="bet button"
        ):
            # check that the opportunity still exists then click on the button TODO click two times ??
            data = self.odds_store.data[matched_opponents][bet_name]
            inv_sum = 0

            for outcome_name, outcome in data.outcomes.items():
                inv_sum += 1 / outcome.odd
            if inv_sum < 1:
                if "Accepter les changements" in await bet_button.inner_text():
                    await bet_button.click()

                await bet_button.click()
                # await page.get_by_role("button", "FERMER").click()
                return (
                    True,
                    f"{self.plateform}: every thing available , opportunity kept and bet executed",
                )
            else:
                return (
                    False,
                    f"{self.plateform}: every thing available but opportunity not kept ",
                )

        else:
            return False, f"{self.plateform}: Not available"

    async def get_balance(self, page):
        if not self.is_connected:
            return 0
        balance = page.locator("span.psel-account__value").first
        try:
            amount = await balance.inner_text()
            amount = float(amount[:-1].replace(",", "."))
            self.log(f"Got  balance amount :{amount}")
            return amount
        except Exception as e:
            self.log(f"Unable to get balance amount :{e}")

        return 0

    async def place_combined(self):
        # already filled odds store with the matches for one platform
        # iterate over matches
        # clean if it not alreaduy clean

        combined = []
        page = self.pages[list(self.locators.keys())[0]]
        delete_all = page.locator("span.icon-psel-bin").nth(0)
        await delete_all.click()

        for matched_opponents, v in self.locators.items():

            for bet_name, locators in v.items():
                index = await self.get_winning_index(matched_opponents, bet_name)
                print(f"index here {index}")
                combined.append(locators[int(index)])

        print(combined)

        for locator in combined:
            await locator.click()

        # fill stake
        currency_input = page.locator("input[placeholder='Mise']").nth(0)
        stake = str(stake).replace(".", ",")

        await currency_input.type(stake, delay=100)
        await page.keyboard.press("Tab")

        # bet_button = page.locator("button.wcart-toBetButton")

        # await bet_button.click()

        # may be we need to click on Fermer ?

        # await page.get_by_role("button", "Fermer").click()
