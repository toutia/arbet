import asyncio
import json
import grpc
import browser_service_pb2
import browser_service_pb2_grpc


def get_value_from_path(data, path):
    """Retrieve the value from the nested dictionary at the specified path."""
    # do not include matches at the end
    for key in path:
        data = data.get(key, {})
    return data


def filter_paths(nested_dict, paths):
    """Filter out the values associated with the list of paths."""
    return {tuple(path): get_value_from_path(nested_dict, path) for path in paths}


platforms = ["ps", "wm", "bc", "bw", "ub", "nb", "fb"]
platforms = ["ps", "wm", "bc", "bw", "ub", "nb"]
with open("paths.json", "r") as f:
    paths = json.load(f)
leagues = {
    # ("football", "laliga"): ["villarreal_espanyol"],
    # ("football", "d1-japon"): ["avispa-fukuoka_okayama"],
    # ("football", "ligue-1-mcdonalds"): ["lille_marseille"],
    # ("football", "premier-league"): ["nottingham-f_brentford"],
    # ("football", "d1-colombie"): ["fortaleza-fc_indep-medellin"],
    # ("football", "d1-argentine"): ["ca-platense_ca-talleres"],
    # ("football", "champions-league"): ["fc-barcelone_inter-milan"],
    # ("football", "d1-lettonie"): ["fk-tukums-2000_bfc-daugavpils"],
    # ("football", "afc-champions-league"): ["al-nassr_kawasakifront"],
    # ("football", "premier-league"): [
    #     "newcastle_chelsea",
    #     "tottenham_crystal-palace",
    #     "man-united_west-ham",
    #     "liverpool_arsenal",
    # ]
    # ("football", "ligue-1-mcdonalds"): ["marseille_rennes"],
    # ("football", "d1-paraguay"): ["guarani_cerro-porteno"],
    # ("tennis", "live"): ["l-musetti_d-medvedev"],
    ("football", "laliga"): ["valladolid_gerone"],
}


options = [
    ("grpc.max_metadata_size", 32768),
    ("grpc.max_send_message_length", 50 * 1024 * 1024),
    ("grpc.max_receive_message_length", 50 * 1024 * 1024),
]
for (sport, league), matches in leagues.items():
    for match in matches:
        print(
            f"🔍 Scraper activated for [{sport} | {league}] → Match : {match.replace('_', ' vs ')}"
        )
with grpc.insecure_channel("localhost:50052", options=options) as channel:
    stub = browser_service_pb2_grpc.BrowserServiceStub(channel)

    # Start the browser
    response = stub.StartBrowser(
        browser_service_pb2.PlatformsFilter(platforms=platforms)
    )
    print(f"Start Browser: {response.message}")
    filtered_leagues = filter_paths(paths, list(leagues.keys()))
    filters = []
    for path, v in filtered_leagues.items():
        sport = path[0]
        matches = leagues[path]
        for platform, link in v.items():
            if platform in platforms:
                print(platform, link, matches)
                # here send the matches filter matches

                filter = browser_service_pb2.MatchesFilter(
                    platform=platform,
                    link=link,
                    matches=matches,
                    sport=sport,
                )
                filters.append(filter)
    command = browser_service_pb2.Command(
        filters=filters, execute_arbitrage=True, execute_bets=False
    )
    try:
        response = stub.MonitorMatches(command)
    except Exception as e:
        print(e)
    print(f"Monitoring for {platforms}: {response.message}")
