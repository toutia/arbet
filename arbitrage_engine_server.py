import asyncio
from datetime import datetime
import json
from queue import Queue
import time
import grpc
from collections import defaultdict
from concurrent import futures
from playwright.async_api import async_playwright
from BetaFbManager import FbManager
from BetaPsManager import PsManager
from BetaWmManager import WmManager
from BetaBcManager import BcManager
from BetaUbManager import UbManager
from BetaBwManager import BwManager
from BetaNbManager import NbManager

from odds_store import OddsStore
import browser_service_pb2
import browser_service_pb2_grpc
from utils import (
    bc_connect,
    bw_connect,
    get_similar_key,
    nb_connect,
    ps_connect,
    ub_connect,
    wm_connect,
    compute_arbitrage_stakes,
)


class BrowserManager(browser_service_pb2_grpc.BrowserServiceServicer):
    def __init__(self):
        self.playwright = None
        self.browser = None
        self.contexts = {}  # Platform-specific browser contexts
        self.odds_store = OddsStore()
        self.predicts = {}
        self.cleaned_predicts = {}
        self.manager_classes = {
            "ps": PsManager,
            "wm": WmManager,
            "bc": BcManager,
            "ub": UbManager,
            "bw": BwManager,
            "nb": NbManager,
            "fb": FbManager,
        }
        self.managers = {}
        # self.threshold = 0.03
        self.balances = defaultdict(float)
        self.check_match = {}
        self.executed_opportunities = 0
        self.max_executed = 1
        self.place_bets = False
        self.check_interval = defaultdict(list)
        self.lock = asyncio.Lock()  # Use asyncio lock for async safety
        self.processing = False
        self.pick_interval = 0.3
        self.normal_interval = 1
        self.match_ended = defaultdict(bool)

        self.readiness_flags = {}
        self.execute_arbitrage = False
        self.execute_bets = False
        with open("config.json") as f:
            self.credentials = json.load(f)

        self.to_end = Queue()

    async def StartBrowser(self, request, context):
        async with self.lock:
            platforms = request.platforms
            if self.playwright is None:
                self.playwright = await async_playwright().start()
                self.browser = await self.playwright.chromium.connect_over_cdp(
                    "http://127.0.0.1:9222/"
                )
                context = self.browser.contexts[0]
                if "ps" in platforms:
                    page = context.pages[-1]
                    await ps_connect(page, self.credentials)
                    await context.storage_state(path="state.json")

                if "wm" in platforms:

                    page = await context.new_page()
                    await wm_connect(page, self.credentials)

                if "bw" in platforms:

                    page = await context.new_page()
                    await bw_connect(page, self.credentials)

                if "bc" in platforms:
                    page = await context.new_page()
                    await bc_connect(page, self.credentials)

                if "ub" in platforms:
                    page = await context.new_page()
                    await ub_connect(page, self.credentials)

                if "nb" in platforms:
                    page = await context.new_page()
                    await nb_connect(page, self.credentials)

                return browser_service_pb2.Response(
                    status="success", message="Browser started."
                )
            return browser_service_pb2.Response(
                status="error", message="Browser is already running."
            )

    def get_platform_manager(self, platform, context):
        return self.manager_classes[platform](context, self.odds_store, self)

    def register_matches(self, matches):
        for match in matches:
            if match not in self.odds_store.data:
                self.odds_store.data[match] = {}
                self.check_interval[match] = [self.normal_interval, ""]

    async def handle_ending_matches(self):
        """
        closes matches when an arbitrage opportunity is executed successfully or when match is ended

        """
        # locate elapsed time using page

        while True:
            # check the queue
            match = None
            try:
                match = self.to_end.get(block=False)
            except Exception as e:
                pass

            if match:
                self.log(f"{match}  Need to be ended")
                for platform in self.managers:
                    for t in self.managers[platform].monitors[match]:
                        t.cancel()
                        try:
                            await t
                        except asyncio.CancelledError as e:

                            self.log(
                                "Task Canceled due to match termination or arbitrage opportunity execution"
                            )
                        except Exception as e:
                            self.log(str(e))
                    await self.managers[platform].pages[match].close()

            await asyncio.sleep(60)

    async def MonitorMatches(self, request, context):

        self.execute_arbitrage = request.execute_arbitrage
        self.execute_bets = request.execute_bets
        emoji = "✅" if self.execute_arbitrage else "❌"
        self.log(f"{emoji} Arbitrage execution : {self.execute_arbitrage}")
        emoji = "✅" if self.execute_bets else "❌"
        self.log(f"{emoji} Combined bets  execution : {self.execute_bets}")
        tasks = []
        async with self.lock:
            for filter in request.filters:
                platform = filter.platform
                link = filter.link
                matches = filter.matches
                sport = filter.sport
                self.register_matches(matches)

                if platform not in self.contexts:
                    context = await self.browser.new_context(
                        no_viewport=True,
                        storage_state="state.json" if platform == "ps" else None,
                    )
                    self.contexts[platform] = context

                context = self.contexts[platform]
                if platform not in self.managers:
                    manager = self.get_platform_manager(platform, context)
                    self.managers[platform] = manager
                manager = self.managers[platform]

                tasks.append(
                    asyncio.create_task(manager.get_bets(link, matches, sport))
                )
                #     link, matches, sport
                # )  # Ensur
                # await manager.get_bets(e get_bets() is async
        tasks.append(asyncio.create_task(self.handle_ending_matches()))
        await asyncio.gather(*tasks, return_exceptions=True)

        self.odds_store.visualize()
        if self.execute_bets:
            # handle only "ps" for the moment
            execution_platform = "ps"

            for k, v in list(self.predicts.items()):
                matched_opponents = get_similar_key(k, self.odds_store.data)
                if matched_opponents in self.odds_store.data:
                    self.cleaned_predicts[matched_opponents] = self.predicts[k]

            print(self.cleaned_predicts)

            self.odds_store.visualize()

            # for each much in odds store
            # iterate over outcomes for bet name
            # if outcome is best for platform
            # and outcome underestimates event (compare adjust probability (1.05/odd with probability from predicts ))
            # add (match,bet_name, odd_identifier ) to list
            # selct groups of one , two or max three where every match is used once

            # for every bet in group of 1 place bet  from  0.1 to 2
            # for every bet in group of 2 palce combined   0.1 to 1
            # for evry bet in group of 3 place combined    0.1 to 0.6

        return browser_service_pb2.Response(status="success", message="Started !")

    async def PlaceBet(self, request, context):
        async with self.lock:
            platform = request.platform

            manager = self.managers[platform]

            await manager.place_combined()

        return browser_service_pb2.Response(
            status="success", message="placed combined  "
        )

    async def ShutdownBrowser(self, request, context):
        async with self.lock:
            if self.browser:
                await self.browser.close()
                self.browser = None
            if self.playwright:
                await self.playwright.stop()
                self.playwright = None
            return browser_service_pb2.Response(
                status="success", message="Browser shutdown."
            )

    def log(self, message):
        now = datetime.now().strftime("%H:%M:%S.%f")[:-3]  # Cut to milliseconds
        print(f"[{now}][Server] {message}")

    async def SubmitOpportunity(self, opponents, bet_name):
        if self.execute_arbitrage:
            self.processing = True

            print(self.balances)
            # may be  accelerate the rate of check by manager temporarimly here
            data = self.odds_store.data[opponents][bet_name]
            inv_sum = 0
            odds = []
            platforms = set()
            ok = True

            for outcome_name, outcome in data.outcomes.items():

                odd = outcome.odd
                odds.append(odd)
                platform = outcome.platform
                if platform in platforms:
                    ok = False
                platforms.add(platform)
                inv_sum += 1 / outcome.odd
            if inv_sum < 1 and ok and self.executed_opportunities < self.max_executed:
                self.log(f"  💰 Arbitrage Opportunity ACCEPTED : {inv_sum } ! 🚀")
                stakes, profits = compute_arbitrage_stakes(odds, total_stake_euro=10)
                self.log(f"Odds : {odds}")
                self.log(f"Stakes (euros): {stakes}")
                self.log(f"Profit per outcome (euros): {profits}")

                # placing bet logic
                sorted_outcomes = sorted(
                    data.outcomes.items(), key=lambda item: item[1].odd
                )
                # Create all tasks
                tasks = []
                for odd_identifier, outcome in sorted_outcomes:
                    platform = outcome.platform
                    stake = stakes[odd_identifier]
                    task = self.managers[platform].place_bet(
                        opponents, bet_name, odd_identifier, stake
                    )
                    tasks.append(task)
                for i in range(len(tasks)):
                    self.readiness_flags[i] = ""
                # Run them all concurrently and wait for results
                results = await asyncio.gather(*tasks, return_exceptions=True)

                # Process results
                statuses = []
                for result in results:
                    if isinstance(result, Exception):
                        self.log(f"Error during bet execution: {result}")
                        statuses.append(False)
                    else:
                        status, msg = result
                        self.log(
                            f"Status of bet execution : {status}| message :  {msg}"
                        )
                        statuses.append(status)

                if all(statuses):
                    self.executed_opportunities += 1
                    self.to_end.put(opponents)
            else:
                self.execute_arbitrage = False
                self.log(
                    f"  💰 Arbitrage Opportunity REFUSED : {inv_sum} | executed :  {self.executed_opportunities} / {self.max_executed}  | plateforms {platforms}! 🚀"
                )

            self.processing = False


async def serve():
    server = grpc.aio.server(futures.ThreadPoolExecutor(max_workers=10))
    browser_service_pb2_grpc.add_BrowserServiceServicer_to_server(
        BrowserManager(), server
    )
    server.add_insecure_port("[::]:50052")
    await server.start()
    print("gRPC server running on port 50052...")
    await server.wait_for_termination()


if __name__ == "__main__":
    asyncio.run(serve())  # Start the async gRPC server
