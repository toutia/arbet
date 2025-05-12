import asyncio
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict
import time
from collections import defaultdict


@dataclass
class Outcome:
    odd: float
    platform: str


@dataclass
class MatchOdds:
    outcomes: Dict[int, Outcome] = field(default_factory=dict)
    last_updated: float = field(default_factory=time.time)


class OddsStore:
    def __init__(self):
        self.data = defaultdict(dict)
        self.lock = asyncio.Lock()
        self.bet_outcomes = {"1N2": 3}  # suppose it is football need to udjust

    async def update(self, opponents, bet_name, odd_identifier, odd, platform):

        # update logic

        if opponents not in self.data or self.data[opponents] == {}:
            self.data[opponents][bet_name] = MatchOdds()
        bet = self.data[opponents][bet_name]
        current = bet.outcomes.get(odd_identifier, None)

        if (
            not current
            or odd > current.odd
            or (
                odd < current.odd and current.platform == platform
            )  # sending 1 belongs here
            # or odd == 1
        ):
            async with self.lock:

                bet.outcomes[odd_identifier] = Outcome(odd, platform)
                bet.last_updated = time.time()

            inv_sum = 0
            for outcome_name, outcome in bet.outcomes.items():
                inv_sum += 1 / outcome.odd

            self.log(f"🎯 Opponents: {opponents}")
            self.log(f"🎯 bet Name: {bet_name}")
            formatted_time = datetime.fromtimestamp(bet.last_updated).strftime(
                "%H:%M:%S.%f"
            )[
                :-3
            ]  # trim to milliseconds
            self.log(f"⏱ Last Updated: {formatted_time}")

            self.log("  🧾 Outcomes:")
            for outcome_name, outcome in bet.outcomes.items():
                self.log(
                    f"    - {outcome_name:20} ➤  Odd: {outcome.odd:.2f}  |  Platform: {outcome.platform}"
                )
            if inv_sum < 1 and len(bet.outcomes) == self.bet_outcomes[bet_name]:
                self.log("  💰 Arbitrage Opportunity FOUND! 🚀")
                return True
            else:
                self.log("  ⚖️  No Arbitrage")
                return False

        return False

    def log(self, message):
        now = datetime.now().strftime("%H:%M:%S.%f")[:-3]  # Cut to milliseconds
        print(f"[{now}][odds_store] {message}")

    def visualize(self):
        self.log("🧠 Current Odds Store:" + "=" * 40)
        for opponents, bets in self.data.items():
            for bet_name, bet_data in bets.items():
                self.log(f"🎯 Opponents: {opponents}")
                self.log(f"🎯 bet Name: {bet_name}")
                formatted_time = datetime.fromtimestamp(bet_data.last_updated).strftime(
                    "%H:%M:%S.%f"
                )[
                    :-3
                ]  # trim to milliseconds
                self.log(f"⏱ Last Updated: {formatted_time}")

                self.log("  🧾 Outcomes:")
                inv_sum = 0
                for outcome_name, outcome in bet_data.outcomes.items():
                    inv_sum += 1 / outcome.odd
                    self.log(
                        f"    - {outcome_name:20} ➤  Odd: {outcome.odd:.2f}  |  Platform: {outcome.platform}"
                    )
                if inv_sum < 1:
                    self.log("  💰 Arbitrage Opportunity FOUND! 🚀")
                else:
                    self.log("  ⚖️  No Arbitrage")
                self.log("-" * 40)
