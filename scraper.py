import asyncio
import grpc
import browser_service_pb2
import browser_service_pb2_grpc
import time
import yaml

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
    for key in path:
        data = data.get(key, {})
    return data


def filter_paths(nested_dict, paths):
    """Filter out the values associated with the list of paths."""
    return {tuple(path): get_value_from_path(nested_dict, path) for path in paths}


class Scraper:

    def __init__(self):

        self.plateforms = ["pi"]
        # self.plateforms = ["wm", "ps", "bc", "ub","bw","pi"]
        self.leagues = {
            "france": {
                "football": {
                    "ligue-1-mcdonalds": {
                        "ps": "https://www.enligne.parionssport.fdj.fr/paris-football/france/ligue-1-mcdonalds",
                        "wm": "https://www.winamax.fr/paris-sportifs/sports/1/7/4",
                        "bc": "https://www.betclic.fr/football-sfootball/ligue-1-mcdonald-s-c4",
                        "ub": "https://www.unibet.fr/sport/football/france/ligue-1-mcdonalds",
                        "bw":"https://sports.bwin.fr/fr/sports/football-4/paris-sportifs/france-16/ligue-1-102843",
                        "pi":"https://www.pinnacle.com/fr/soccer/france-ligue-1/matchups/#all"
                    },
                    "ligue-2-bkt": {
                        "ps": "https://www.enligne.parionssport.fdj.fr/paris-football/france/ligue-2-bkt",
                        "wm": "https://www.winamax.fr/paris-sportifs/sports/1/7/19",
                        "bc": "https://www.betclic.fr/football-sfootball/ligue-2-bkt-c19",
                        "ub":"https://www.unibet.fr/sport/football/france/ligue-2-bkt",
                        "bw":"https://sports.bwin.fr/fr/sports/football-4/paris-sportifs/france-16/ligue-2-102376",
                        "pi":"https://www.pinnacle.com/fr/soccer/france-ligue-2/matchups/#all"
                    },
                    "premier-league": {
                        "ps": "https://www.enligne.parionssport.fdj.fr/paris-football/angleterre/premier-league",
                        "wm": "https://www.winamax.fr/paris-sportifs/sports/1/1/1",
                        "bc": "https://www.betclic.fr/football-sfootball/angl-premier-league-c3",
                        "ub":  "https://www.unibet.fr/sport/football/angleterre/premier-league",
                        "bw":"https://sports.bwin.fr/fr/sports/football-4/paris-sportifs/angleterre-14/premier-league-102841",
                        "pi":"https://www.pinnacle.com/fr/soccer/england-premier-league/matchups/#all"
                    },
                }
            }
        }
        self.filter = [
            ["france", "football", "ligue-1-mcdonalds"],
            # ["france", "football", "ligue-2-bkt"],
            # ["france", "football", "premier-league"],
        ]

    async def get_bets(self):

        with grpc.insecure_channel("localhost:50052") as channel:
            stub = browser_service_pb2_grpc.BrowserServiceStub(channel)

            # Start the browser
            response = stub.StartBrowser(browser_service_pb2.Empty())
            print(f"Start Browser: {response.message}")
            filtered_leagues = filter_paths(self.leagues, self.filter)
            for path, v in filtered_leagues.items():
                for plateform, link in v.items():
                    if plateform in self.plateforms:
                        print(plateform, link)
                        command = browser_service_pb2.Command(
                            plateform=plateform, link=link
                        )
                        response = stub.GetBets(command)
                        print(f"Monitoring for {plateform}: {response.message}")


if __name__ == "__main__":
    scraper = Scraper()
    asyncio.run(scraper.get_bets())
    # bets = scraper.get_bets(league="ligue-2-bkt")
