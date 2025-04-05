import asyncio
from dataclasses import dataclass, field
from typing import Dict
import time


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
        self.data = {}
        self.lock = asyncio.Lock()

    async def update(self, bet_identifier, odd_identifier, odd, platform):
        async with self.lock:
            # update logic

            if bet_identifier not in self.data:
                self.data[bet_identifier] = MatchOdds()

            current = self.data[bet_identifier].outcomes.get(odd_identifier, None)

            # Only update if new odd is better or odd is reduced by the same plateform
            # (TODO still need to trigger other plateforms for this bet another plateform odd can be better without having changed )
            if (
                not current
                or odd > current.odd
                or (odd < current.odd and current.platform == platform)
            ):
                self.data[bet_identifier].outcomes[odd_identifier] = Outcome(
                    odd, platform
                )
                self.data[bet_identifier].last_updated = time.time()

    def check_arbitrage(self, bet_identifier: str) -> bool:
        bet = self.data.get(bet_identifier, None)
        if not bet:
            return False

        inverse_sum = sum(1 / o.odd for o in bet.outcomes.values())
        return inverse_sum < 1  # Arbitrage exists if this is true

    def visualize(self):
        print("\n🧠 Current Odds Store:\n" + "=" * 40)
        for bet_identifier, bet_data in self.data.items():
            print(f"🎯 Bet ID: {bet_identifier}")
            print(
                f"  ⏱ Last Updated: {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(bet_data.last_updated))}"
            )
            print("  🧾 Outcomes:")
            inv_sum = 0
            for outcome_name, outcome in bet_data.outcomes.items():
                inv_sum += 1 / outcome.odd
                print(
                    f"    - {outcome_name:20} ➤  Odd: {outcome.odd:.2f}  |  Platform: {outcome.platform}"
                )
            if inv_sum < 1:
                print("  💰 Arbitrage Opportunity FOUND! 🚀")
            else:
                print("  ⚖️  No Arbitrage")
            print("-" * 40)
