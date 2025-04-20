from fuzzywuzzy import fuzz
import random
import asyncio
import os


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

    return [s if s != 0 else 0.5 for s in stakes], profits


async def type_like_human(page, text: str, min_delay=0.05, max_delay=0.2):
    for char in text:
        await page.keyboard.type(char)
        await asyncio.sleep(random.uniform(min_delay, max_delay))


async def human_like_mouse_move(page, locator, start_pos=None):

    await locator.wait_for(state="visible")

    box = await locator.bounding_box()
    print(box)
    if not box:
        print("Could not get bounding box.")
        return None

    # Final destination is a random point within the element
    dest_x = box["x"] + random.uniform(15, box["width"] - 15)
    dest_y = box["y"] + random.uniform(15, box["height"] - 15)

    # Start from provided position, or random position on screen
    viewport = page.viewport_size or {"width": 1920, "height": 1080}
    if start_pos:
        start_x, start_y = start_pos
    else:
        start_x = random.randint(0, int(viewport["width"] / 2))
        start_y = random.randint(0, int(viewport["height"] / 2))

    # Random number of steps
    steps = random.randint(1, 10)

    for i in range(steps):
        t = i / steps
        jitter_x = random.uniform(-3, 3)
        jitter_y = random.uniform(-3, 3)
        move_x = start_x + (dest_x - start_x) * t + jitter_x
        move_y = start_y + (dest_y - start_y) * t + jitter_y
        print(f"Moving to: {move_x}, {move_y}")
        await page.mouse.move(move_x, move_y)

        await asyncio.sleep(random.uniform(0.01, 0.05))

    # Final precise move to the target point
    await page.mouse.move(dest_x, dest_y)

    # Return final position
    return (dest_x, dest_y)
