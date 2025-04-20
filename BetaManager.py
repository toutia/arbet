from datetime import datetime
import asyncio
from collections import defaultdict
import random
from locators.all import get_platform_bet_locators
import json

from utils import type_like_human
from playwright.async_api import TimeoutError as PlaywrightTimeoutError
import redis.asyncio as redis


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
        self.redis = redis.Redis(host="localhost", port=6379, decode_responses=True)
        self.pubsub = self.redis.pubsub()
        # TODO  per match is better
        self.available = True
        with open("config.json") as f:
            self.credentials = json.load(f)

    async def get_messages(self):
        messages = []
        while True:
            # Poll for messages and collect all available ones
            message = await self.pubsub.get_message(ignore_subscribe_messages=True)
            if message is None:
                break  # No more messages, stop polling
            if message["type"] == "message":
                messages.append(message["data"])  # Store the message data
        return messages

    def should_trigger(self, current_state: bool) -> bool:
        # Trigger only when going from True -> False
        if self.available is True and current_state is False:
            self.available = False
            return True

        # If recovered, allow future triggers again
        if current_state is True:
            self.available = True

        return False

    async def monitor_element_changes(
        self, matched_opponents, bet_name, odd_identifier, locator
    ):

        await self.pubsub.subscribe("check_match")

        previous_text = await locator.text_content()
        check_interval = 0.5
        available = True
        while True:
            # read environment variable to decide whether to update after other platfoms are disbled

            try:
                data = None
                async with self.browser_manager.lock:
                    message = await self.pubsub.get_message(
                        ignore_subscribe_messages=True
                    )  # Get all messages available
                    #                 # {
                    #     'type': 'message',
                    #     'pattern': None,
                    #     'channel': b'check_match',   # <--- This tells you the source
                    #     'data': b'some message data'
                    # }

                    if message:
                        data = message["data"]
                        if data == matched_opponents:
                            print(
                                f"Received message to check_match  : {matched_opponents}"
                            )
                available = await self.check_availability(
                    locator,
                    matched_opponents,
                    bet_name,
                    odd_identifier,
                    name="odd button",
                )
                if self.should_trigger(available):

                    await self.redis.publish("check_match", matched_opponents)

                    print(
                        f"Set {matched_opponents} to be rechecked (odds to be updated ) by all monitors even if their values didn't change"
                    )
                    continue

                current_text = await locator.text_content()
            except Exception as e:
                print(f"{self.plateform }  unable to get odd value: {e}")
            # print(
            #     f"[{time.strftime('%H:%M:%S')}] Checking  {bet_identifier}: {odd_identifier} in {self.plateform}"
            # )
            if current_text != previous_text or (data and data == matched_opponents):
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

    async def get_winning_index(self, match_opponents, bet_name):

        context = self.browser_manager.browser.contexts[0]

        page = context.pages[0]

        text_area = page.locator('textarea[placeholder="Message ChatGPT"]')
        prompt = f"""Given these match opponents : { match_opponents } that will play soon a football match what is your prediction for {bet_name} that is the match result * \
           reply just by  0 if you  say team 1 ,   1 if it will be a draw and  2 for team 2 winning the match \
           consider all the circomstances (player absence stage of the comptition , mentality , advantage , motivation ...) """

        for char in prompt:
            await page.keyboard.type(char)
            await asyncio.sleep(random.uniform(0.05, 0.2))

        await page.locator('button[data-testid="send-button"]').click()

        text = await page.locator('//p[@data-start="0"]').last.text_content()

        print(text)

        return text

    async def check_availability(
        self, locator, matched_opponents, bet_name, odd_identifier, name="odd button"
    ):

        try:
            if await locator.count() == 0:
                print(
                    f"platform {self.plateform} : {name}  does not exist  | odd : {matched_opponents}:{bet_name }:{odd_identifier}  "
                )
                await self.odds_store.update(
                    matched_opponents,
                    bet_name,
                    int(odd_identifier),
                    1,
                    self.plateform,
                )
                return False
            if not (await locator.is_enabled() and await locator.is_visible()):
                print(
                    f"platform {self.plateform} : {name}  is not enabled or not visible  | odd : {matched_opponents}:{bet_name }:{odd_identifier}"
                )
                await self.odds_store.update(
                    matched_opponents,
                    bet_name,
                    int(odd_identifier),
                    1,
                    self.plateform,
                )
                return False

            classes = await locator.get_attribute("class")

            if classes and "disabled" in classes:
                print(
                    f"platform {self.plateform} : {name}  is disabled by class  | odd : {matched_opponents}:{bet_name }:{odd_identifier}"
                )
                await self.odds_store.update(
                    matched_opponents,
                    bet_name,
                    int(odd_identifier),
                    1,
                    self.plateform,
                )
                return False
            return True

        except PlaywrightTimeoutError as e:
            print(f"[Timeout] Locator timeout: {e}")
            return False
        except Exception as e:
            print(f"Unexpected error in locator count: {e}")
            return False
