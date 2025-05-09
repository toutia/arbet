import asyncio
import grpc
import browser_service_pb2
import browser_service_pb2_grpc


"""
a plateform == a context 
a match == a page 
start browser creates a new context == new plateform 
open only matches that are playing today 
the browser server maintains the different contexts + different pages + different monitors 
the scrapes iterates over diferent platefoms = for every plateform open a context with all leagues = for evry league todays matches are openned in new tabs and actual page (league page is closed )
for evry bet start a thread to monitor changes 
maintain a redis with releveant bets  = threads update the redis store 

 self.links = {
            "ps": [
                "https://www.enligne.parionssport.fdj.fr/paris-football/france/ligue-1-mcdonalds",
                # "https://www.enligne.parionssport.fdj.fr/paris-football/france/ligue-2-bkt",
                # "https://www.enligne.parionssport.fdj.fr/paris-football/france/coupe-de-france-fff",
                # "https://www.enligne.parionssport.fdj.fr/paris-football/france/d1-arkema-f",
                # "https://www.enligne.parionssport.fdj.fr/paris-football/angleterre/premier-league",
                # "https://www.enligne.parionssport.fdj.fr/paris-football/angleterre/fa-cup",
                # "https://www.enligne.parionssport.fdj.fr/paris-football/angleterre/championship",
                # "https://www.enligne.parionssport.fdj.fr/paris-football/allemagne/bundesliga-1",
            ],
            "wm": ["https://www.winamax.fr/paris-sportifs/sports/1/7/4"],
        }
"""


def get_value_from_path(data, path):
    """Retrieve the value from the nested dictionary at the specified path."""
    # do not include matches at the end
    for key in path:
        data = data.get(key, {})
    return data


def filter_paths(nested_dict, paths):
    """Filter out the values associated with the list of paths."""
    return {tuple(path): get_value_from_path(nested_dict, path) for path in paths}


class Scraper:

    def __init__(self):

        # self.plateforms = ["ps"]
        self.plateforms = ["ps", "wm", "bc", "bw", "ub", "nb"]
        # self.plateforms = ["ps", "wm", "bc", "bw", "ub"]
        self.paths = {
            "football": {
                "d1-japon": {
                    "ps": "https://www.enligne.parionssport.fdj.fr/paris-football/japon/d1-japon",
                    "wm": "https://www.winamax.fr/paris-sportifs/sports/1/52/82",
                    "bc": "https://www.betclic.fr/football-sfootball/japon-j-league-c503",
                    "ub": "https://www.unibet.fr/sport/football/japon/j1-league",
                    "bw": "https://sports.bwin.fr/fr/sports/football-4/paris-sportifs/japon-52/j-league-102360",
                    "nb": "https://www.netbet.fr/football/japon/j-league",
                },
                "ligue-1-mcdonalds": {
                    "ps": "https://www.enligne.parionssport.fdj.fr/paris-football/france/ligue-1-mcdonalds",
                    "wm": "https://www.winamax.fr/paris-sportifs/sports/1/7/4",
                    "bc": "https://www.betclic.fr/football-sfootball/ligue-1-mcdonald-s-c4",
                    "ub": "https://www.unibet.fr/sport/football/france/ligue-1-mcdonalds",
                    "bw": "https://sports.bwin.fr/fr/sports/football-4/paris-sportifs/france-16/ligue-1-102843",
                    "nb": "https://www.netbet.fr/football/france/ligue-1-mcdonald-stm",
                },
                "d1-estonie": {
                    "ps": " https://www.enligne.parionssport.fdj.fr/paris-football/estonie/d1-estonie",
                    "wm": "https://www.winamax.fr/paris-sportifs/sports/1/92/618",
                    "bc": "https://www.betclic.fr/football-sfootball/estonie-meistriliiga-c3299",
                    "ub": "https://www.unibet.fr/sport/football/estonie/meistriliiga",
                    "bw": "https://sports.bwin.fr/fr/sports/football-4/paris-sportifs/france-16/ligue-1-102843",
                    "pi": "https://www.pinnacle.com/fr/soccer/france-ligue-1/matchups/#all",
                },
                "d1-lettonie": {
                    "ps": "https://www.enligne.parionssport.fdj.fr/paris-football/lettonie/d1-lettonie"
                },
                "ligue-2-bkt": {
                    "ps": "https://www.enligne.parionssport.fdj.fr/paris-football/france/ligue-2-bkt",
                    "wm": "https://www.winamax.fr/paris-sportifs/sports/1/7/19",
                    "bc": "https://www.betclic.fr/football-sfootball/ligue-2-bkt-c19",
                    "ub": "https://www.unibet.fr/sport/football/france/ligue-2-bkt",
                    # manipulate url exemple /france then select comptition
                    "bw": "https://sports.bwin.fr/fr/sports/football-4/paris-sportifs/france-16/ligue-2-102376",
                    "nb": "https://www.netbet.fr/football/france/ligue-2-bkt-r",
                },
                "premier-league": {
                    "ps": "https://www.enligne.parionssport.fdj.fr/paris-football/angleterre/premier-league",
                    "wm": "https://www.winamax.fr/paris-sportifs/sports/1/1/1",
                    "bc": "https://www.betclic.fr/football-sfootball/angl-premier-league-c3",
                    "ub": "https://www.unibet.fr/sport/football/angleterre/premier-league",
                    "bw": "https://sports.bwin.fr/fr/sports/football-4/paris-sportifs/angleterre-14/premier-league-102841",
                    "nb": "https://www.netbet.fr/football/angleterre/premier-league",
                },
                "champions-league": {
                    "ps": "https://www.enligne.parionssport.fdj.fr/paris-football/coupes-d-europe/championsleague",
                    "wm": "https://www.winamax.fr/paris-sportifs/sports/1/800000542/151665",
                    "bc": "https://www.betclic.fr/football-sfootball/ligue-des-champions-c8",
                    "ub": "https://www.unibet.fr/sport/football/europe/ligue-des-champions",
                    "bw": "https://sports.bwin.fr/fr/sports/football-4/paris-sportifs/europe-7/ligue-des-champions-0:3",
                    "pi": "https://www.pinnacle.com/fr/soccer/uefa-champions-league/matchups/#all",
                    "nb": "https://www.netbet.fr/football/ligue-des-champions/ligue-des-champions",
                },
                "europa-league": {
                    "ps": "https://www.enligne.parionssport.fdj.fr/paris-football/coupes-d-europe/europa-league",
                    "wm": "https://www.winamax.fr/paris-sportifs/sports/1/800000542/10909",
                    "bc": "https://www.betclic.fr/football-sfootball/ligue-europa-c3453",
                    "ub": "https://www.unibet.fr/sport/football/europe/ligue-europa",
                    "bw": "https://sports.bwin.fr/fr/sports/football-4/paris-sportifs/europe-7/europa-league-0:5",
                    "nb": "https://www.netbet.fr/football/ligue-europa/ligue-europa",
                },
                "afc-champions-league": {
                    "ps": "https://www.enligne.parionssport.fdj.fr/paris-football/asie/afc-champions-league",
                    "wm": "https://www.winamax.fr/paris-sportifs/sports/1/4/10172",
                    "bc": "https://www.betclic.fr/live",
                    "ub": "https://www.unibet.fr/live",
                    "bw": "https://sports.bwin.fr/fr/sports/en-direct/football-4",
                    "nb": "https://www.netbet.fr/football/ligue-des-champions/ligue-des-champions",
                },
                "d1-paraguay": {
                    "bw": "https://sports.bwin.fr/fr/sports/football-4/paris-sportifs/paraguay-48/primera-division-apertura-102267",
                    "ps": "https://www.enligne.parionssport.fdj.fr/paris-football/paraguay/d1-paraguay",
                    "wm": "https://www.winamax.fr/paris-sportifs/sports/1/280/3133",
                    "bc": "https://www.betclic.fr/football-sfootball/paraguay-primera-division-c5642",
                    "ub": "https://www.unibet.fr/sport/football/paraguay/primera-division",
                    "nb": "https://www.netbet.fr/football/paraguay/primera-division",
                },
                "d1-colombie": {
                    "bw": "https://sports.bwin.fr/fr/sports/football-4/paris-sportifs/colombie-45/primera-a-apertura-102161",
                    "ps": "https://www.enligne.parionssport.fdj.fr/paris-football/colombie/d1-colombie",
                    "wm": "https://www.winamax.fr/paris-sportifs/sports/1/274/19232",
                    "bc": "https://www.betclic.fr/football-sfootball/colombie-primera-a-c5500",
                    "ub": "https://www.unibet.fr/sport/football/colombie/primera-a",
                    "nb": "https://www.netbet.fr/football/colombie/primera-a",
                },
                "d1-argentine": {
                    "ps": "https://www.enligne.parionssport.fdj.fr/paris-en-direct/3180109/ca-platense-vs-ca-talleres"
                },
                "laliga": {
                    "ps": "https://www.enligne.parionssport.fdj.fr/paris-football/espagne/laliga",
                    "wm": "https://www.winamax.fr/paris-sportifs/sports/1/32/36",
                    "bc": "https://www.betclic.fr/football-sfootball/espagne-laliga-c7",
                    "ub": "https://www.unibet.fr/sport/football/espagne/laliga",
                    "bw": "https://sports.bwin.fr/fr/sports/football-4/paris-sportifs/espagne-28/laliga-102829",
                    "nb": "https://www.netbet.fr/football/espagne/laliga",
                },
            },
            "tennis": {
                "monte-carlo": {
                    "ps": "https://www.enligne.parionssport.fdj.fr/paris-tennis/atp/monte-carlo",
                    "wm": "https://www.winamax.fr/paris-sportifs/sports/5/3/157507",
                    "bc": "https://www.betclic.fr/tennis-stennis/monte-carlo-atp-c106",
                    "ub": "https://www.unibet.fr/sport/tennis/atp/atp-1000-monte-carlo",
                    "bw": "https://sports.bwin.fr/fr/sports/tennis-5/paris-sportifs/atp-6/atp-monte-carlo-mon-terre-12675",
                    "nb": "https://www.netbet.fr/tennis/atp/monte-carlo-monaco",
                },
                "live": {
                    "ps": "https://www.enligne.parionssport.fdj.fr/paris-en-direct",
                    "wm": "https://www.winamax.fr/paris-sportifs/live",
                    "bc": "https://www.betclic.fr/live",
                    "ub": "https://www.unibet.fr/live",
                    "bw": "https://sports.bwin.fr/fr/sports/en-direct/tennis-5",
                    "nb": "https://www.netbet.fr/paris-en-direct",
                },
            },
        }
        self.leagues = {
            # ("football", "laliga"): ["villarreal_espanyol"],
            # ("football", "d1-japon"): ["avispa-fukuoka_okayama"],
            # ("football", "ligue-1-mcdonalds"): ["lille_marseille"],
            # ("football", "premier-league"): ["nottingham-f_brentford"],
            # ("football", "d1-colombie"): ["fortaleza-fc_indep-medellin"],
            # ("football", "d1-argentine"): ["ca-platense_ca-talleres"],
            # ("football", "champions-league"): ["fc-barcelone_inter-milan"],
            # ("football", "d1-lettonie"): ["fk-tukums-2000_bfc-daugavpils"],
            # ("football", "afc-champions-league"): ["al-nassr_kawasakifront"],
            ("football", "laliga"): ["las-palmas_rayo-vallecano"],
            # ("tennis", "live"): ["m-barrios-vera_j-munar"],
        }

    async def get_bets(self):
        options = [
            ("grpc.max_metadata_size", 32768),
            ("grpc.max_send_message_length", 50 * 1024 * 1024),
            ("grpc.max_receive_message_length", 50 * 1024 * 1024),
        ]
        for (sport, league), matches in self.leagues.items():
            for match in matches:
                print(
                    f"🔍 Scraper activated for [{sport} | {league}] → Match : {match.replace('_', ' vs ')}"
                )
        with grpc.insecure_channel("localhost:50052", options=options) as channel:
            stub = browser_service_pb2_grpc.BrowserServiceStub(channel)

            # Start the browser
            response = stub.StartBrowser(browser_service_pb2.Empty())
            print(f"Start Browser: {response.message}")
            filtered_leagues = filter_paths(self.paths, list(self.leagues.keys()))

            for path, v in filtered_leagues.items():
                sport = path[0]
                matches = self.leagues[path]
                for plateform, link in v.items():
                    if plateform in self.plateforms:
                        print(plateform, link, matches)
                        # here send the matches filter self.matches

                        command = browser_service_pb2.Command(
                            plateform=plateform,
                            link=link,
                            matches=matches,
                            sport=sport,
                        )
                        try:
                            response = stub.GetBets(command)
                        except Exception as e:
                            print(e)
                        print(f"Monitoring for {plateform}: {response.message}")


if __name__ == "__main__":
    scraper = Scraper()
    asyncio.run(scraper.get_bets())
    # bets = scraper.get_bets(league="ligue-2-bkt")
