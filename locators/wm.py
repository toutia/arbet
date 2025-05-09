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
        spans = page.locator(
            "//div[@role='grid']/div/div[1][//span[1]/div[normalize-space(text())='Résultat']]//span"
        )

        for i in range(1, 4):
            locators.append(spans.nth(i))
    except Exception as e:
        print(f"Error in {bet_type} {sport}: {e}")
    return locators


def get_1n2_tennis(sport, page, bet_type):
    locators = []
    try:
        buttons = page.locator(
            "//div[@role='grid']/div/div[1][//span[1]/div[normalize-space(text())='Vainqueur']]//span"
        )
        for i in range(1, 3):
            locators.append(buttons.nth(i))
    except Exception as e:
        print(f"Error in {bet_type} {sport}: {e}")
    return locators


def get_over_under_football(sport, page, bet_type):
    locators = []

    return locators
