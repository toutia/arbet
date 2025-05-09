import asyncio
from datetime import datetime
import json
import time
import grpc
from collections import defaultdict
from concurrent import futures
from playwright.async_api import async_playwright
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
        self.manager_classes = {
            "ps": PsManager,
            "wm": WmManager,
            "bc": BcManager,
            "ub": UbManager,
            "bw": BwManager,
            "nb": NbManager,
        }
        self.managers = {}
        # self.threshold = 0.03
        self.balances = defaultdict(float)
        self.check_match = {}
        self.executed_opportunities = 0
        self.max_executed = 20
        self.check_interval = defaultdict(list)
        self.lock = asyncio.Lock()  # Use asyncio lock for async safety
        self.processing = False
        self.pick_interval = 0.3
        self.normal_interval = 1
        self.match_ended = defaultdict(bool)
        self.place_bets = False
        self.readiness_flags = {}
        with open("config.json") as f:
            self.credentials = json.load(f)

    async def StartBrowser(self, request, context):
        async with self.lock:
            if self.playwright is None:
                self.playwright = await async_playwright().start()
                self.browser = await self.playwright.chromium.connect_over_cdp(
                    "http://127.0.0.1:9222/"
                )
                context = self.browser.contexts[0]

                page = context.pages[-1]
                await ps_connect(page, self.credentials)
                await context.storage_state(path="state.json")

                page = await context.new_page()
                await wm_connect(page, self.credentials)

                page = await context.new_page()
                await bw_connect(page, self.credentials)

                page = await context.new_page()
                await bc_connect(page, self.credentials)

                page = await context.new_page()
                await ub_connect(page, self.credentials)

                page = await context.new_page()
                await nb_connect(page, self.credentials)

                return browser_service_pb2.Response(
                    status="success", message="Browser started."
                )
            return browser_service_pb2.Response(
                status="error", message="Browser is already running."
            )

    def get_plateform_manager(self, plateform, context):
        return self.manager_classes[plateform](context, self.odds_store, self)

    async def GetBets(self, request, context):
        async with self.lock:
            plateform = request.plateform
            link = request.link
            matches = request.matches
            sport = request.sport

            if plateform not in self.contexts:
                context = await self.browser.new_context(
                    no_viewport=True,
                    storage_state="state.json" if plateform == "ps" else None,
                )
                self.contexts[plateform] = context

            context = self.contexts[plateform]
            if plateform not in self.managers:
                manager = self.get_plateform_manager(plateform, context)
                self.managers[plateform] = manager
            manager = self.managers[plateform]

            for match in matches:
                self.check_interval[match] = [self.normal_interval, ""]

            await manager.get_bets(link, matches, sport)  # Ensure get_bets() is async
            self.odds_store.visualize()

        return browser_service_pb2.Response(status="success", message="Monitoring bets")

    async def PlaceCombined(self, request, context):
        async with self.lock:
            plateform = request.plateform

            manager = self.managers[plateform]

            await manager.place_combined()  # Ensure get_bets() is async

        return browser_service_pb2.Response(
            status="success", message="placed combined "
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
                    self.log(f"Status of bet execution : {status}| message :  {msg}")
                    statuses.append(status)

            if all(statuses):
                self.executed_opportunities += 1
                self.match_ended[opponents] = True
        else:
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
