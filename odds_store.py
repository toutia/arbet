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

    async def update(self, opponents, bet_name, odd_identifier, odd, platform):

        # update logic

        if opponents not in self.data:
            self.data[opponents][bet_name] = MatchOdds()

        current = self.data[opponents][bet_name].outcomes.get(odd_identifier, None)

        async with self.lock:
            if (
                not current
                or odd > current.odd
                or (
                    odd < current.odd and current.platform == platform
                )  # sending 1 belongs here
                # or odd == 1
            ):
                bet = self.data[opponents][bet_name]
                bet.outcomes[odd_identifier] = Outcome(odd, platform)
                bet.last_updated = time.time()
                now = datetime.now().strftime("%H:%M:%S.%f")[:-3]
                print(f"🎯 Opponents: {opponents}")
                print(f"🎯 bet Name: {bet_name}")

                print(
                    f"  ⏱ Last Updated: {time.strftime('%H:%M:%S.%f', time.localtime(bet.last_updated))[:-3]}"
                )
                print("  🧾 Outcomes:")
                inv_sum = 0
                for outcome_name, outcome in bet.outcomes.items():
                    inv_sum += 1 / outcome.odd
                    print(
                        f"    - {outcome_name:20} ➤  Odd: {outcome.odd:.2f}  |  Platform: {outcome.platform}"
                    )

                return inv_sum < 1  # Arbitrage exists if this is true

        return False

    def visualize(self):
        print("\n🧠 Current Odds Store:\n" + "=" * 40)
        for opponents, bets in self.data.items():
            for bet_name, bet_data in bets.items():
                print(f"🎯 Opponents: {opponents}")
                print(f"🎯 bet Name: {bet_name}")

                print(
                    f"  ⏱ Last Updated: {time.strftime('%H:%M:%S.%f', time.localtime(bet_data.last_updated))[:-3]}"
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
