from datetime import datetime, timedelta

import re
import time
import asyncio

import regex

from BetaManager import Manager
from utils import get_similar_key, type_like_human


class BcManager(Manager):

    def __init__(self, context, odds_store, browser_manager):
        super().__init__(context, odds_store, browser_manager)
        self.plateform = "bc"

    async def get_match_locators(self, page):

        return (
            await page.locator("sports-events-event-card")
            .filter(has_not_text="Parier")
            .locator(".event")
            .all()
        )

    async def accept_cookies(self, page):
        if self.accepted_cookies == False:
            await page.get_by_text("Continuer sans accepter").click(timeout=3000)
            self.accepted_cookies = True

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

    async def get_balance(self, page):
        if not self.is_connected:
            return 0
        balance = page.locator("div.header_wallet").first
        try:
            amount = await balance.inner_text()
            amount = float(amount.split()[0].replace(",", "."))
            return amount
        except Exception as e:
            self.log(f"Unable to get balance amount : {e}")
        return 0

    async def get_match_info(self, e):
        scoreboard = e.locator("scoreboards-scoreboard-global")

        # can have 3 buttons in the middle for draw
        text = await scoreboard.first.inner_text()

        text_only = [
            line
            for line in text.splitlines()
            if regex.search(r"\p{L}", line, regex.UNICODE)
        ]

        first = text_only[0]
        second = text_only[-1]
        return first, second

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

                    await e.click(modifiers=["Control"])
                    new_page = await new_page_info.value
                    await new_page.wait_for_load_state("domcontentloaded")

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
            page = self.pages[matched_opponents]
            main_div = page.locator("div.progressiveBettingSlip")
            text = await main_div.locator(
                "div.progressiveBettingSlip_headerTitle"
            ).inner_text()
            selections_number = int(text.split()[0])
            if selections_number > 0:
                more = main_div.locator("span.icon_more").nth(0)
                await more.click()
                trash = main_div.locator("span.icon_trash").nth(0)
                await trash.click()
            odd_locator = self.locators[matched_opponents][bet_name][odd_identifier]
            await odd_locator.click(timeout=2000, force=True)
            # in order for trash to appear

            # fill stake
            currency_input = main_div.locator("input[name='stakeField']").nth(0)
            stake = str(stake).replace(".", ",")
            await currency_input.fill(stake, timeout=2000)

            bet_button = main_div.locator("button[id='betBtn']")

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
