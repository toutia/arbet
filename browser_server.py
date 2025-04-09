import asyncio
import grpc
from collections import defaultdict
from concurrent import futures
from playwright.async_api import async_playwright

from BetaPsManager import PsManager
from BetaWmManager import WmManager
from BetaBcManager import BcManager
from BetaUbManager import UbManager
from BetaBwManager import BwManager
from BetaPiManager import PiManager
from BetaNbManager import NbManager
from odds_store import OddsStore
import browser_service_pb2
import browser_service_pb2_grpc


class BrowserManager(browser_service_pb2_grpc.BrowserServiceServicer):
    def __init__(self):
        self.playwright = None
        self.browser = None
        self.contexts = {}  # Platform-specific browser contexts
        self.matches = {}
        self.odds_store = OddsStore()
        self.manager_classes = {
            "ps": PsManager,
            "wm": WmManager,
            "bc": BcManager,
            "ub": UbManager,
            "bw": BwManager,
            "pi": PiManager,
            "nb": NbManager,
        }
        self.managers = {}
        self.lock = asyncio.Lock()  # Use asyncio lock for async safety

    async def StartBrowser(self, request, context):
        async with self.lock:
            if self.playwright is None:
                self.playwright = await async_playwright().start()
                self.browser = await self.playwright.chromium.connect_over_cdp(
                    "http://127.0.0.1:9222/"
                )
                return browser_service_pb2.Response(
                    status="success", message="Browser started."
                )
            return browser_service_pb2.Response(
                status="error", message="Browser is already running."
            )

    def get_plateform_manager(self, plateform, context):
        return self.manager_classes[plateform](context, self.odds_store)

    async def GetBets(self, request, context):
        print(request)
        async with self.lock:
            plateform = request.plateform
            link = request.link
            matches = request.matches

            if plateform not in self.contexts:
                context = await self.browser.new_context(no_viewport=True)
                self.contexts[plateform] = context

            context = self.contexts[plateform]
            if plateform not in self.managers:
                manager = self.get_plateform_manager(plateform, context)
                self.managers[plateform] = manager
            manager = self.managers[plateform]

            await manager.get_bets(link, matches)  # Ensure get_bets() is async
            self.odds_store.visualize()

        return browser_service_pb2.Response(status="success", message="Monitoring bets")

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
