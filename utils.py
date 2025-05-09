import json

import random
import asyncio
import os
from playwright.sync_api import TimeoutError


from rapidfuzz import process, fuzz

import re


def word_overlap_score(target, key):
    # Split strings by underscores and hyphens
    target_words = set(re.split(r"[-_]", target.lower()))
    key_words = set(re.split(r"[-_]", key.lower()))

    # Calculate the overlap
    overlap = target_words.intersection(key_words)
    # handle the case where some key words are only part of target words
    partial_overlap = 0
    for w in key_words:
        if any(w in w1 for w1 in target_words):
            partial_overlap += len(w)
    for w in target_words:
        if any(w in w1 for w1 in key_words):
            partial_overlap += len(w)

    # Return the ratio of overlapping words to the total number of words in the larger set
    # print(
    #     len(overlap) / max(len(target_words), len(key_words)) * 100
    #     + partial_overlap * 2
    # )
    return (
        len(overlap) / max(len(target_words), len(key_words)) * 100
        + partial_overlap * 5
    )  # Scale to pe


def get_similar_key(target, data_dict, threshold=70):
    keys = list(data_dict.keys())

    result = process.extractOne(target, keys, scorer=fuzz.token_sort_ratio)

    if result is not None:
        match, score, _ = result
        if score >= threshold:
            return match
        else:
            score = score + word_overlap_score(target, match)

            if score >= threshold:
                return match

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
    # print(box)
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
        # print(f"Moving to: {move_x}, {move_y}")
        await page.mouse.move(move_x, move_y)

        await asyncio.sleep(random.uniform(0.01, 0.05))

    # Final precise move to the target point
    await page.mouse.move(dest_x, dest_y)

    # Return final position
    return (dest_x, dest_y)


async def wm_connect(page, credentials):
    await page.goto("https://www.winamax.fr/")
    balance = page.locator("div#money-block  div.value").first
    try:
        # Try to find the locator within 3 seconds
        await balance.wait_for(state="visible", timeout=3000)
    except TimeoutError as e:
        connection_button = page.locator('a[id="login-link"]')
        await connection_button.click()
        iframe = page.frame(name="login")
        email = iframe.locator("input[placeholder='Email ou numéro de mobile']").first

        await email.click(force=True)
        await asyncio.sleep(1)

        await email.fill(credentials["email"])

        password = iframe.locator("input[placeholder='Mot de passe']")
        await asyncio.sleep(1)
        await password.fill(credentials["password"])

        await asyncio.sleep(1.3)
        connection_button = iframe.get_by_role("button", name="Se connecter")

        await connection_button.click()

        validation_button = page.get_by_role("button", name="Valider")
        try:
            # Try to find the locator within 3 seconds
            await validation_button.click(timeout=2000)
            await asyncio.sleep(2)
            await type_like_human(page, "20/05/1990")
            await asyncio.sleep(1.3)
            await validation_button.click(timeout=2000)
        except TimeoutError as e:
            print("It s OK winamax is not suspecting the connexion")

    print("WM Writing cookies to file ")
    cookies = await page.context.cookies([page.url])
    with open("cookies/wm_cookies.json", "w") as f:
        json.dump(cookies, f, indent=2)


async def bw_connect(page, credentials):
    await page.goto("https://sports.bwin.fr")
    balance = page.locator("div.user-balance").first
    try:

        await balance.wait_for(state="visible", timeout=10000)

    except TimeoutError as e:

        connection_button = page.locator("span", has_text="Ouvrir une session")
        last_pos = await human_like_mouse_move(page, connection_button)

        await page.mouse.click(last_pos[0], last_pos[1])

        email = page.locator("input#userId")
        if await email.input_value() != credentials["email"]:
            last_pos = await human_like_mouse_move(page, email, start_pos=last_pos)
            await asyncio.sleep(random.uniform(0.1, 4.3))
            await page.mouse.click(last_pos[0], last_pos[1])
            await asyncio.sleep(random.uniform(0.1, 4.3))

            await email.press("Control+A")  # Select all
            await email.press("Backspace")  # Delete selected text
            await asyncio.sleep(random.uniform(0.1, 4.3))
            await type_like_human(page, credentials["email"])

        password = page.locator("div#password input")
        # last_pos = await human_like_mouse_move(page, password, start_pos=last_pos)
        # await page.mouse.click(last_pos[0], last_pos[1])

        await password.click()

        await asyncio.sleep(random.uniform(0.1, 4.3))
        # await password.fill(credentials["password"])
        await type_like_human(page, credentials["password"])
        await asyncio.sleep(random.uniform(0.1, 4.3))
        connection_button = page.get_by_role("button", name="se connecter")

        await page.keyboard.press("Enter")

        await asyncio.sleep(random.uniform(2, 6))

    cookies = await page.context.cookies([page.url])
    print("BW Writing cookies to file ")
    with open("cookies/bw_cookies.json", "w") as f:
        json.dump(cookies, f, indent=2)


async def ps_connect(page, credentials):
    await page.goto("https://www.enligne.parionssport.fdj.fr/")
    balance = page.locator("span.psel-account__value").first
    try:

        await balance.wait_for(state="visible", timeout=3000)

    except TimeoutError as e:

        connection_button = page.get_by_role("button", name="se connecter")

        await page.keyboard.press("Enter")

        await asyncio.sleep(random.uniform(0.1, 4.3))

        connection_button = page.locator('button[pselautotestid="header_auth_btn"]')
        await connection_button.click()
        email = page.locator('input[name="email"]')
        await email.click()
        await email.type(credentials["email"], delay=200)
        await page.keyboard.press("Tab")
        await asyncio.sleep(random.uniform(0.1, 4.3))
        await page.keyboard.press("Tab")

        await page.keyboard.press("Tab")

        await page.keyboard.type(credentials["password"], delay=100)
        await asyncio.sleep(random.uniform(0.1, 4.3))
        await page.keyboard.press("Tab")
        await asyncio.sleep(random.uniform(0.1, 4.3))
        await page.keyboard.press("Tab")
        await page.keyboard.type("20051990", delay=100)
        await page.keyboard.press("Tab")
        await asyncio.sleep(random.uniform(0.1, 4.3))
        await page.keyboard.press("Enter")

        try:
            #  has_text=re.compile("parier", re.IGNORECASE)
            await page.get_by_text("Non, merci").click(timeout=3000)
            await page.get_by_role("button", name="Continuer").click(timeout=1000)
        except Exception as e:
            pass

    cookies = await page.context.cookies([page.url])
    print("PS Writing cookies to file ")
    with open("cookies/ps_cookies.json", "w") as f:
        json.dump(cookies, f, indent=2)


async def bc_connect(page, credentials):
    await page.goto("https://www.betclic.fr/")
    balance = page.locator("div.header_wallet").first
    try:

        await balance.wait_for(state="visible", timeout=3000)

    except TimeoutError as e:

        connection_button = page.locator('button[data-qa="commonSignInButton"]')
        async with page.expect_navigation():
            await connection_button.click()

        box_header = page.locator("div.box_header")

        await box_header.click(force=True)
        await page.keyboard.press("Tab")

        await type_like_human(page, credentials["email"])
        await page.keyboard.press("Tab")

        await type_like_human(page, credentials["password"])

        connection_button = page.get_by_role("button", name="Connexion")

        await connection_button.click()

        try:
            validation_button = page.get_by_role("button", name="Valider")
            await validation_button.click(timeout=2000)
            await asyncio.sleep(2)
            await type_like_human(page, "20/05/1990")
            await validation_button.click()

        except TimeoutError as e:
            print("ok no validation needed of new device after connexion")

    cookies = await page.context.cookies([page.url])
    print("BC Writing cookies to file ")
    with open("cookies/bc_cookies.json", "w") as f:
        json.dump(cookies, f, indent=2)


async def ub_connect(page, credentials):
    await page.goto("https://www.unibet.fr/")
    balance = page.locator("span.balance-real-value").first
    try:

        await balance.wait_for(state="visible", timeout=3000)

    except TimeoutError as e:
        connection_button = page.get_by_role("button", name="Se connecter")

        await connection_button.click()

        email = page.locator("div.login-textfield-wrapper__username input")

        await email.click(force=True)
        await asyncio.sleep(3)
        await email.fill(credentials["email"])

        password = page.locator("div.login-textfield-wrapper__password input")
        await asyncio.sleep(1)
        await password.fill(credentials["password"])

        try:
            birth = page.locator("div.login-textfield-wrapper__birthday input")
            await asyncio.sleep(1)
            await birth.fill("20051990", timeout=1000)
        except Exception as e:
            print("Ok ub not asking for birth no new device detected")

        connection_button = page.get_by_role("button", name="Connexion")

        await connection_button.click()
        await asyncio.sleep(3)

    cookies = await page.context.cookies([page.url])
    print("UB Writing cookies to file ")
    with open("cookies/ub_cookies.json", "w") as f:
        json.dump(cookies, f, indent=2)


async def nb_connect(page, credentials):
    await page.goto("https://www.netbet.fr/")
    iframe = page.frame(name="pam_account")
    balance = iframe.locator("span#nb-user-balance").first
    try:

        await balance.wait_for(state="visible", timeout=3000)

    except TimeoutError as e:
        #
        email = iframe.locator("input#login")

        await email.click()
        await asyncio.sleep(1)
        await email.fill(credentials["email"])
        await asyncio.sleep(1)

        password = iframe.locator("input#password-login")
        await asyncio.sleep(1)

        await password.click()
        await asyncio.sleep(1)
        await password.fill(credentials["password"])

        # Locate the button inside the iframe's content
        signin_button = iframe.locator("button#signin")

        # Wait for the button to be visible and then click it
        await signin_button.click()

        await asyncio.sleep(3)

    cookies = await page.context.cookies([page.url])
    print("NB Writing cookies to file ")
    with open("cookies/nb_cookies.json", "w") as f:
        json.dump(cookies, f, indent=2)
