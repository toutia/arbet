from datetime import datetime
import asyncio
from collections import defaultdict
from locators.all import get_platform_bet_locators
import json


def nested_dict():
    return defaultdict(nested_dict)


class Manager:

    def __init__(self, context, odds_store, browser_manager):
        self.context = context
        self.odds_store = odds_store
        self.plateform = "ps"
        self.accepted_cookies = False
        self.is_connected = False
        self.bets = ["1N2"]
        self.locators = nested_dict()
        self.browser_manager = browser_manager
        self.pages = {}
        with open("config.json") as f:
            self.credentials = json.load(f)

    async def monitor_element_changes(
        self, matched_opponents, bet_name, odd_identifier, locator
    ):

        previous_text = await locator.text_content()
        check_interval = 0.5

        while True:
            try:
                current_text = await locator.text_content()
            except Exception as e:
                print(f"{self.plateform }  unable to get odd value: {e}")
            # print(
            #     f"[{time.strftime('%H:%M:%S')}] Checking  {bet_identifier}: {odd_identifier} in {self.plateform}"
            # )
            if current_text != previous_text:
                now = datetime.now()
                timestamp = now.strftime("%H:%M:%S.") + f"{now.microsecond // 1000:03d}"
                log_line = (
                    f"[{timestamp}] Element changed match : {matched_opponents} | bet : {bet_name}  | "
                    f"odd : {odd_identifier} in plateform {self.plateform} |  {previous_text} --->  {current_text}"
                )
                print(log_line)
                # with giveninformation updated central store for bets

                await self.odds_store.update(
                    matched_opponents,
                    bet_name,
                    int(odd_identifier),
                    float(current_text.replace(",", ".")),
                    self.plateform,
                )
                bet_data = self.odds_store.data[matched_opponents][bet_name]

                dt = datetime.fromtimestamp(bet_data.last_updated)
                print(f"🎯 Opponents: {matched_opponents}")
                print(f"🎯 bet Name: {bet_name}")
                formatted_time = (
                    dt.strftime("%Y-%m-%d %H:%M:%S.") + f"{dt.microsecond // 1000:03d}"
                )
                print(f"  ⏱ Last Updated: {formatted_time}")
                print("  🧾 Outcomes:")
                inv_sum = 0
                for outcome_name, outcome in bet_data.outcomes.items():
                    inv_sum += 1 / outcome.odd
                    print(
                        f"    - {outcome_name:20} ➤  Odd: {outcome.odd:.2f}  |  Platform: {outcome.platform}"
                    )
                if inv_sum < 1:
                    print("  💰 Arbitrage Opportunity FOUND! 🚀")
                    await self.browser_manager.SubmitOpportunity(
                        matched_opponents, bet_name
                    )
                    check_interval = 0.2
                else:
                    print("  ⚖️  No Arbitrage")
                    check_interval = 0.5
                print("-" * 40)
                previous_text = current_text

            await asyncio.sleep(check_interval)

    def fire_and_log(self, coro):
        async def wrapper():
            try:
                await coro
            except Exception as e:
                print(f"{self.plateform }  Background task exception: {e}")

        asyncio.create_task(wrapper())

    def get_bet_locators(self, sport, page, bet_type):
        return get_platform_bet_locators(self.plateform, sport, page, bet_type)
