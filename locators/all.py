from locators import ps, wm, bw, bc, ub, nb


def get_platform_bet_locators(platform, sport, page, bet_type):
    platform_handlers = {
        "ps": ps.get_locators,
        "wm": wm.get_locators,
        "bc": bc.get_locators,
        "bw": bw.get_locators,
        "ub": ub.get_locators,
        "nb": nb.get_locators,
    }

    if platform not in platform_handlers:
        raise ValueError(f"No handler for platform: {platform}")

    return platform_handlers[platform](sport, page, bet_type)
