from datetime import datetime, timedelta

import time
import asyncio

from BetaManager import Manager
from utils import get_similar_key


class NbManager(Manager):

    def __init__(self, context, odds_store, browser_manager):
        super().__init__(context, odds_store, browser_manager)
        self.plateform = "nb"

    async def get_match_locators(self, page):

        return await page.locator("div.lines").locator("div.part-1").all()

    async def accept_cookies(self, page):
        if self.accepted_cookies == False:
            await page.get_by_role("button", name="Accepter").click()
            self.accepted_cookies = True

    def get_opponents(self, page):

        return "_".join(page.url.split("/")[-1].split("-")[1:]).strip().lower()

    def is_less_than(self, n_hours, day_str="", time_str=""):
        # handle live matches exclude for the moment
        if "LIVE" in time_str:
            return False
        french_months = {
            "janv.": "01",
            "févr.": "02",
            "mars": "03",
            "avr.": "04",
            "mai": "05",
            "juin": "06",
            "juil.": "07",
            "août": "08",
            "sept.": "09",
            "oct.": "10",
            "nov.": "11",
            "déc.": "12",
        }
        now = datetime.now()

        # à 19h45  = 19:45 today
        hour, minute = time_str.split(":")

        day_str = " ".join(day_str.split()[1:])
        for fr, num in french_months.items():
            day_str = day_str.replace(fr, num)
        target_time = datetime.strptime(
            f"{day_str} 2025 {hour}:{minute}", "%d %m %Y %H:%M"
        )

        return target_time - now < timedelta(hours=n_hours)

    async def get_day_time(self, e):
        day_div = e.locator("div.date-event span:nth-child(1)")
        time_div = e.locator("div.date-event span:nth-child(2)")

        day_str = time_str = "LIVE"
        if day_div:
            day_str = await day_div.inner_text()
        if time_div:
            time_str = await time_div.inner_text()

        return day_str, time_str

    async def connect(self, page):
        # Locate the iframe element

        iframe = page.frame(name="pam_account")  #

        await asyncio.sleep(1)

        email = iframe.locator("input#login")

        await email.click()
        await asyncio.sleep(1)
        await email.fill(self.credentials["email"])
        await asyncio.sleep(1)

        password = iframe.locator("input#password-login")
        await asyncio.sleep(1)

        await password.click()
        await asyncio.sleep(1)
        await password.fill(self.credentials["password"])

        # Locate the button inside the iframe's content
        signin_button = iframe.locator("button#signin")

        # Wait for the button to be visible and then click it
        await signin_button.click()

        await asyncio.sleep(3)

        self.is_connected = True

    async def get_balance(self, page):
        iframe = page.frame(name="pam_account")  #
        if not self.is_connected:
            return 0
        balance = iframe.locator("span#nb-user-balance").first
        try:
            amount = await balance.inner_text()
            amount = float(amount.split()[0].replace(",", "."))
            self.log(f"Got  balance amount :{amount}")
            return amount
        except Exception as e:
            self.log(f"Unable to get balance amount : {e}")
        return 0

    async def get_bets(self, link, matches, sport):
        page = await self.context.new_page()
        await page.goto(link)
        await self.accept_cookies(page)
        if not self.is_connected:
            await self.connect(page)

        await page.goto(link)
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
            async with self.context.expect_page() as new_page_info:
                await e.click(modifiers=["Control"], force=True)
                new_page = await new_page_info.value
                await new_page.wait_for_load_state("domcontentloaded")
                opponents = self.get_opponents(new_page)
                print(opponents)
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
                            odd = await loc.inner_text()
                            print(odd)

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
        main_div = page.locator("div#bettingslip-component").nth(0)

        odd_locator = self.locators[matched_opponents][bet_name][odd_identifier]
        # in order for trash to appear

        text = await main_div.inner_text()
        print(text)
        if "prochain" not in text:
            trash = main_div.locator("span#bettingslip-empty-all").nth(0)
            await trash.click()

        await odd_locator.click()
        # fill stake
        currency_input = main_div.locator("input[class='autostake-input-container']")
        stake = str(stake).replace(".", ",")
        await currency_input.press("Control+A")  # Select all
        await currency_input.press("Backspace")  # Delete selected text
        await currency_input.type(stake, delay=100)
        await page.keyboard.press("Tab")

        bet_button = main_div.locator("button[id='bettingslip-submit']")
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
