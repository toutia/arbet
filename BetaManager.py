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
        self.monitors = defaultdict(list)
        # TODO  per match is better
        self.available = True
        with open("config.json") as f:
            self.credentials = json.load(f)

    async def connect(self):
        # Load cookies from EditThisCookie
        with open(f"cookies/{self.plateform}_cookies.json", "r") as f:
            raw_cookies = json.load(f)
            await self.context.add_cookies(raw_cookies)

        self.accepted_cookies == True
        self.is_connected = True

    def log(self, message):
        now = datetime.now().strftime("%H:%M:%S.%f")[:-3]  # Cut to milliseconds
        print(f"[{now}][{self.plateform}]{message}")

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
        """
        monitor one odd value oidd_identifier  corresponding to the bet_name market for the matched_opponents match using locator already identified
        """

        self.log(
            f" [{matched_opponents}] [{bet_name}] [{odd_identifier}] Started Monitoring"
        )

        # allow page to stabilize

        await asyncio.sleep(3)

        # odd value when monitoring starts
        previous_text = await locator.inner_text()
        # the odd value should be rechecked evry check_interval (can be changed dynamically to be more reactive to arbitrage opportunities)
        # static for the moment
        pick_interval = self.browser_manager.pick_interval
        normal_interval = self.browser_manager.normal_interval
        # when a major event happens exemple a goal , red card .. platfoms have a tendency to make odds unavailable
        # initialy available
        available = True
        while True:
            check_interval, platform = self.browser_manager.check_interval[
                matched_opponents
            ]

            try:
                # is my value available ?
                available = await self.check_availability(
                    locator,
                    matched_opponents,
                    bet_name,
                    odd_identifier,
                    name="odd button",
                )

                if not available:
                    if check_interval != pick_interval:
                        self.browser_manager.check_interval[matched_opponents] = [
                            pick_interval,
                            self.plateform,
                        ]
                        self.log(
                            f" [{matched_opponents}] [{bet_name}] [{odd_identifier}] Changed check interval from normal_interval to pick_interval : Odd not available !"
                        )
                    continue
                elif check_interval != normal_interval and platform == self.plateform:

                    self.browser_manager.check_interval[matched_opponents] = [
                        normal_interval,
                        self.plateform,
                    ]
                    self.log(
                        f" [{matched_opponents}] [{bet_name}] [{odd_identifier}] Changed check interval from pick_interval to normal_interval : Odd available !"
                    )

                current_text = await locator.inner_text()
                if current_text != previous_text:
                    self.log(
                        f" {matched_opponents} | bet : {bet_name}  |odd : {odd_identifier}  |  {previous_text} --->  {current_text}"
                    )
                float_value = 1
                try:
                    float_value = float(current_text.replace(",", "."))
                except Exception as e:
                    self.log(
                        f"Error when getting the value : the text can not be converted to float {current_text if current_text else 'None' }: {str(e)}"
                    )

                arbitrage = await self.odds_store.update(
                    matched_opponents,
                    bet_name,
                    int(odd_identifier),
                    float_value,
                    self.plateform,
                )
                if arbitrage:
                    if check_interval != pick_interval:
                        self.browser_manager.check_interval[matched_opponents] = [
                            pick_interval,
                            self.plateform,
                        ]
                        self.log(
                            f"[{matched_opponents}] [{bet_name}] [{odd_identifier}] Changed check interval from normal_interval to pick_interval : arbitrage opportunity  !"
                        )
                    if not self.browser_manager.processing:
                        await self.browser_manager.SubmitOpportunity(
                            matched_opponents, bet_name
                        )
                elif check_interval != normal_interval and platform == self.plateform:
                    self.browser_manager.check_interval[matched_opponents] = [
                        normal_interval,
                        self.plateform,
                    ]
                    self.log(
                        f"[{matched_opponents}] [{bet_name}] [{odd_identifier}] Changed check interval from pick_interval to normal_interval : No arbitrage ! "
                    )

                previous_text = current_text
            except Exception as e:
                print(str(e))
                self.log(
                    f"Unexpected error in background task monitoring  {matched_opponents} | bet : {bet_name}  |odd : {odd_identifier} : {str(e)}"
                )
            # if check_interval == pick_interval:
            #     self.log(
            #         f"[{matched_opponents}] [{bet_name}] [{odd_identifier}] Checking again in pick_interval seconds "
            #     )

            await asyncio.sleep(check_interval)

    def fire_and_log(self, coro):
        async def wrapper():
            try:
                await coro
            except asyncio.CancelledError:
                self.log("Background task was cancelled")
                raise  # important: re-raise so cancellation propagates
            except Exception as e:
                self.log(f"Background task exception: {e}")

        task = asyncio.create_task(wrapper())
        return task

    def get_bet_locators(self, sport, page, bet_type):
        return get_platform_bet_locators(self.plateform, sport, page, bet_type)

    async def check_availability(
        self, locator, matched_opponents, bet_name, odd_identifier, name="odd button"
    ):

        # TODO if pari suspendu exemple bc = need to click on button Fermer

        try:
            count = await asyncio.wait_for(locator.count(), timeout=0.5)  # seconds
        except Exception as e:
            self.log(
                f"{name}  does not exist  | odd : {matched_opponents}:{bet_name }:{odd_identifier}"
            )
            await self.odds_store.update(
                matched_opponents,
                bet_name,
                int(odd_identifier),
                1,
                self.plateform,
            )
            return False
        try:
            is_visible = await asyncio.wait_for(
                locator.is_visible(timeout=500), timeout=1
            )
        except Exception as e:
            self.log(
                f"{name}  is not visible  | odd : {matched_opponents}:{bet_name }:{odd_identifier}"
            )
            await self.odds_store.update(
                matched_opponents,
                bet_name,
                int(odd_identifier),
                1,
                self.plateform,
            )
            return False

        try:
            is_enabled = await asyncio.wait_for(
                locator.is_enabled(timeout=500), timeout=1
            )
        except Exception as e:
            self.log(
                f"{name}  is not enabled  | odd : {matched_opponents}:{bet_name }:{odd_identifier} "
            )
            await self.odds_store.update(
                matched_opponents,
                bet_name,
                int(odd_identifier),
                1,
                self.plateform,
            )
            return False

        # TODO need to fix for ub
        if self.plateform in ["ps", "wm", "bc", "bw", "nb"]:
            box = await locator.bounding_box()

            if not box or box["width"] == 0 or box["height"] == 0:
                self.log(
                    f"{name}  bounding box is hidden by another layer    | odd : {matched_opponents}:{bet_name }:{odd_identifier} "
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

        # all tests passed
        return True

    async def monitor_match(self, matched_opponents, page):
        # locate elapsed time using page

        loc = page.locator(
            "main#psel-main-content psel-live-timer time.psel-timer"
        ).nth(0)

        while True:
            # get inner-text of elapsed time = try   Only ps doing this for optimization purposes

            if self.plateform == "ps":
                text = ""
                try:
                    text = await loc.inner_text()
                    self.log(f"Checking {matched_opponents} : {text} minutes elapsed ")
                    # 90'+1' minutes elapsed
                    match_is_ended = int(text.split("+")[0][:-1]) == 90
                    if match_is_ended:

                        self.browser_manager.match_ended[matched_opponents] = True
                except Exception as e:
                    self.log(
                        f"Elapsed time unavailable for {matched_opponents}: match not started or break time."
                    )

            if self.browser_manager.match_ended[matched_opponents]:
                for t in self.monitors[matched_opponents]:
                    t.cancel()
                    await t
                    self.log("Task Canceled due to match termination or bet Execution")

            await asyncio.sleep(60)
