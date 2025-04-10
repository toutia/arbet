from fuzzywuzzy import fuzz
import random
import asyncio


def get_similar_key(target, data_dict, threshold=60):
    best_match = None
    best_score = 0

    for key in data_dict.keys():
        score = fuzz.ratio(target.lower(), key.lower())
        if score > best_score:
            best_score = score
            best_match = key

    if best_score >= threshold:
        return best_match
    else:

        return target


def safe_round(stake):
    return round(stake * 2) / 2  # rounds to nearest 0.5


def compute_arbitrage_stakes(odds, total_stake_euro=30.0):
    inverse_sum = sum(1 / o for o in odds)

    if inverse_sum >= 1:
        return 0.50  # No arbitrage

    total_return = total_stake_euro / inverse_sum
    stakes = [total_return / o for o in odds]

    # Normalize so total stakes add up exactly to total_stake_euro
    stake_sum = sum(stakes)
    scaling_factor = total_stake_euro / stake_sum
    stakes = [safe_round(s * scaling_factor) for s in stakes]

    # Calculate profits
    profits = [
        round(stake * odd - total_stake_euro, 2) for stake, odd in zip(stakes, odds)
    ]

    return stakes, profits


async def type_like_human(page, text: str, min_delay=0.05, max_delay=0.2):
    for char in text:
        await page.keyboard.type(char)
        await asyncio.sleep(random.uniform(min_delay, max_delay))
