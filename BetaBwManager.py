from datetime import datetime, timedelta

import json
import random
import time
import asyncio

import regex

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

    async def get_match_info(self, e):

        opponents = e.locator("div.participants-pair-game")

        # can have 3 buttons in the middle for draw
        text = await opponents.first.inner_text()

        text_only = [
            line
            for line in text.splitlines()
            if regex.search(r"\p{L}", line, regex.UNICODE)
        ]

        first = text_only[0]
        second = text_only[-1]
        return first, second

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

        self.log(
            f"Got  {  len(match_locators) if match_locators else 0  } matches in {link} : looking for {matches}"
        )
        found = 0
        for e in match_locators:
            matched_opponents = ""
            try:
                first, second = await self.get_match_info(e)
                matched_opponents = get_similar_key(
                    f"{first}_{second}", self.odds_store.data
                )
                self.log(f"{first}_{second} mapped to {matched_opponents}")
            except Exception as e:
                self.log(e)
            if matched_opponents in matches:
                async with self.context.expect_page() as new_page_info:
                    old_url = page.url
                    await e.click()
                    await page.wait_for_function(
                        "url => window.location.href !== url", arg=old_url
                    )
                    match_url = page.url
                    new_page = await self.context.new_page()
                    await new_page.goto(match_url)
                    await page.go_back()

                    self.pages[matched_opponents] = new_page
                    # to be enhanced
                    for bet_name in self.bets:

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
                            task = self.fire_and_log(
                                self.monitor_element_changes(
                                    matched_opponents,
                                    bet_name,
                                    odd_identifier,
                                    loc,
                                )
                            )
                            self.monitors[matched_opponents].append(task)

                    # fire a background task to monitor the match status
                    task = self.fire_and_log(
                        self.monitor_match(matched_opponents, new_page)
                    )

                    found += 1
                    if found == len(matches):
                        break

        await page.close()

    async def place_bet(self, matched_opponents, bet_name, odd_identifier, stake):

        try:
            self.log(
                f"Recieved bet execution order {matched_opponents}  {bet_name}  {odd_identifier}  {stake}"
            )
            # clean
            page = self.pages[matched_opponents]
            main_div = page.locator("div.betslip__content")
            # in order for trash to appear

            text = await main_div.inner_text()

            if "Aucun" not in text:

                trash = main_div.locator("span.betslip-picks-toolbar__remove-all")
                await trash.click()
                # confirm
                await trash.click()

            odd_locator = self.locators[matched_opponents][bet_name][odd_identifier]
            await odd_locator.click(timeout=2000, force=True)
            # fill stake

            currency_input = main_div.locator("input.stake-input-value")
            stake = str(stake).replace(".", ",")
            await currency_input.click(timeout=2000, force=True)
            await currency_input.press("Control+A")  # Select all
            await currency_input.press("Backspace")  # Delete selected text
            await currency_input.type(stake, delay=20)
            await page.keyboard.press("Tab")

            bet_button = main_div.locator(
                "bs-digital-place-button.betslip-place-button"
            )

            duration = 0
            while True:
                # check that the opportunity still exists then click on the button TODO click two times ??
                data = self.odds_store.data[matched_opponents][bet_name]
                inv_sum = 0
                odds = []
                concerned = False
                for outcome_name, outcome in data.outcomes.items():
                    odd = outcome.odd
                    platform = outcome.platform
                    inv_sum += 1 / odd
                    odds.append(odd)
                    if platform == self.plateform and outcome_name == odd_identifier:
                        concerned = True

                if (
                    inv_sum < 1
                    and concerned
                    and await self.check_availability(
                        bet_button,
                        matched_opponents,
                        bet_name,
                        odd_identifier,
                        name="bet button",
                    )
                ):
                    self.log(
                        f"{matched_opponents}  {bet_name}  {odd_identifier}  {stake}  Bet button is available and ready to be clicked "
                    )
                    self.browser_manager.readiness_flags[odd_identifier] = True
                else:
                    self.browser_manager.readiness_flags[odd_identifier] = False
                    self.log(
                        f" {matched_opponents}  {bet_name}  {odd_identifier}  {stake}  The odds changed New odds {odds} or the odd button is not clickable!"
                    )
                    return (
                        False,
                        f"{self.plateform}: opportunity not kept ",
                    )

                flags = self.browser_manager.readiness_flags.values()
                all_responded = all(f != "" for f in flags)
                all_ready = all(list(flags))
                if all_responded and all_ready:
                    if self.browser_manager.place_bets:
                        await bet_button.click()
                        await page.get_by_role(
                            "button", name=re.compile("fermer", re.IGNORECASE)
                        ).click()
                    self.log(
                        f" {matched_opponents}  {bet_name}  {odd_identifier}  {stake}  Bet executed !"
                    )
                    return (
                        True,
                        f"{self.plateform}: every thing available , opportunity kept and bet executed",
                    )
                await asyncio.sleep(0.2)
                duration += 0.2
                if duration > 2:
                    return (
                        False,
                        f"{self.plateform}: other bet executers didn't get ready quickly {self.browser_manager.readiness_flags}",
                    )

        except Exception as e:
            self.log(f"Error when executing bet: {e}")
            await self.odds_store.update(
                matched_opponents,
                bet_name,
                int(odd_identifier),
                1,
                self.plateform,
            )
            return (
                False,
                f"{self.plateform}: Error when executing bet: {e} ",
            )
