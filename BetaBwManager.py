from datetime import datetime, timedelta

import json
import random
import time
import asyncio

from BetaManager import Manager
from utils import get_similar_key, human_like_mouse_move, type_like_human
import re


class BwManager(Manager):

    def __init__(self, context, odds_store, browser_manager):
        super().__init__(context, odds_store, browser_manager)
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

    async def get_balance(self, page):
        if not self.is_connected:
            return 0
        balance = page.locator("div.user-balance").first
        try:
            amount = await balance.inner_text()
            amount = float(amount.split()[0].replace(",", "."))
            return amount
        except Exception as e:
            self.log(f"Unable to get balance amount : {e}")

        return 0

    async def get_bets(self, link, matches, sport):

        page = await self.context.new_page()
        if not self.is_connected:
            await self.connect()

        await page.goto(link)
        # await self.accept_cookies(page)
        self.browser_manager.balances[self.plateform] = await self.get_balance(page)

        match_locators = await self.get_match_locators(page)

        print(
            f"[{time.strftime('%H:%M:%S')}] Got  {  len(match_locators) if match_locators else 0  } matches locators   in plateform {self.plateform}"
        )
        found = 0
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
                                    matched_opponents,
                                    bet_name,
                                    odd_identifier,
                                    loc,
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
        main_div = page.locator("div.betslip__content")

        odd_locator = self.locators[matched_opponents][bet_name][odd_identifier]
        # in order for trash to appear

        text = await main_div.inner_text()

        if "Aucun" not in text:

            trash = main_div.locator("span.betslip-picks-toolbar__remove-all")
            await trash.click()
            # confirm
            await trash.click()

        await odd_locator.click()
        # fill stake
        currency_input = main_div.locator("input.stake-input-value")
        stake = str(stake).replace(".", ",")
        await currency_input.click()
        await currency_input.press("Control+A")  # Select all
        await currency_input.press("Backspace")  # Delete selected text
        await currency_input.type(stake, delay=100)
        await page.keyboard.press("Tab")

        bet_button = main_div.locator("bs-digital-place-button.betslip-place-button")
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
