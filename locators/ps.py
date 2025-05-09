def get_locators(sport, page, bet_type):
    if sport == "football" and bet_type == "1N2":
        return get_1n2_football(sport, page, bet_type)
    elif sport == "tennis" and bet_type == "1N2":
        return get_1n2_tennis(sport, page, bet_type)
    elif sport == "football" and bet_type == "OverUnder":
        return get_over_under_football(sport, page, bet_type)
    # ...
    else:
        raise ValueError(f"No locator strategy for {sport} - {bet_type}")


def get_1n2_football(sport, page, bet_type):
    locators = []
    try:
        buttons = page.locator(
            "//div[@class='psel-market-card' and .//span[@class='psel-title-market__label' and (normalize-space(text())='1 N 2 - 90 Mins' or normalize-space(text())='1 N 2 - Live 90 Mins')] ]"
        ).first.get_by_role("button")
        for i in range(1, 4):
            locators.append(buttons.nth(i))
    except Exception as e:
        print(f"Error in {bet_type} {sport}: {e}")
    return locators


def get_1n2_tennis(sport, page, bet_type):
    locators = []
    try:
        buttons = page.locator(
            "//div[@class='psel-market-card' and .//span[@class='psel-title-market__label' and (normalize-space(text())='Face à Face - Match' or normalize-space(text())='Face à Face - Live Match')] ]"
        ).first.get_by_role("button")
        for i in range(1, 3):
            locators.append(buttons.nth(i))
    except Exception as e:
        print(f"Error in {bet_type} {sport}: {e}")
    return locators


def get_over_under_football(sport, page, bet_type):
    locators = []
    try:
        buttons = page.locator("sports-markets-single-market").first.locator(
            "button.is-odd"
        )
        for i in range(3):
            locators.append(buttons.nth(i).locator("span.btn_label").nth(1))
    except Exception as e:
        print(f"Error in {bet_type} {sport}: {e}")
    return locators
