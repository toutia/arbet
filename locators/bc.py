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
            "//sports-markets-single-market[//h2[1][normalize-space(text())='Résultat du match (tps rég.)']]"
        ).first.locator("button.is-odd")
        for i in range(3):
            locators.append(buttons.nth(i).locator("span.btn_label").nth(1))
    except Exception as e:
        print(f"Error in {bet_type} {sport}: {e}")
    return locators


def get_1n2_tennis(sport, page, bet_type):
    locators = []
    try:
        buttons = page.locator(
            "sports-markets-single-market[//h2[1][normalize-space(text())='Résultat du match (tps rég.)']]"
        ).first.locator("button.is-odd")
        for i in range(2):
            locators.append(buttons.nth(i).locator("span.btn_label").nth(1))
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
