import asyncio
from dataclasses import dataclass, field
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

    async def update(self, opponents, bet_name, odd_identifier, odd, platform):
        async with self.lock:
            # update logic

            if opponents not in self.data:
                self.data[opponents][bet_name] = MatchOdds()

            current = self.data[opponents][bet_name].outcomes.get(odd_identifier, None)

            # Only update if new odd is better or odd is reduced by the same plateform
            # (TODO still need to trigger other plateforms for this bet another plateform odd can be better without having changed )
            if (
                not current
                or odd > current.odd
                or (odd < current.odd and current.platform == platform)
                or odd == 1
            ):
                self.data[opponents][bet_name].outcomes[odd_identifier] = Outcome(
                    odd, platform
                )
                self.data[opponents][bet_name].last_updated = time.time()

    def check_arbitrage(self, opponents: str, bet_name: str) -> bool:
        try:
            bet = self.data[opponents][bet_name]
        except KeyError as e:
            return False

        inverse_sum = sum(1 / o.odd for o in bet.outcomes.values())
        return inverse_sum < 1  # Arbitrage exists if this is true

    def visualize(self):
        print("\n🧠 Current Odds Store:\n" + "=" * 40)
        for opponents, bets in self.data.items():
            for bet_name, bet_data in bets.items():
                print(f"🎯 Opponents: {opponents}")
                print(f"🎯 bet Name: {bet_name}")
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
