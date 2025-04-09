import time
import asyncio


class Manager:

    def __init__(self, context, odds_store):
        self.context = context
        self.odds_store = odds_store
        self.plateform = "ps"
        self.accepted_cookies = False
        self.bets = ["1N2"]

    async def monitor_element_changes(
        self, matched_opponents, bet_name, odd_identifier, locator, check_interval=2
    ):

        previous_text = await locator.text_content()

        while True:

            current_text = await locator.text_content()
            # print(
            #     f"[{time.strftime('%H:%M:%S')}] Checking  {bet_identifier}: {odd_identifier} in {self.plateform}"
            # )
            if current_text != previous_text:
                print(
                    f"[{time.strftime('%H:%M:%S')}] Element changed match : {matched_opponents} | bet : {bet_name}  | odd : {odd_identifier} in plateform {self.plateform} |  {previous_text} --->  {current_text}"
                )
                # with giveninformation updated central store for bets

                await self.odds_store.update(
                    matched_opponents,
                    bet_name,
                    int(odd_identifier),
                    float(current_text.replace(",", ".")),
                    self.plateform,
                )
                bet_data = self.odds_store.data[matched_opponents][bet_name]

                print(f"🎯 Opponents: {matched_opponents}")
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
                previous_text = current_text

            await asyncio.sleep(check_interval)
