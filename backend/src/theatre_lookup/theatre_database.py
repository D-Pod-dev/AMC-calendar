import json
import time
import xml.etree.ElementTree as ET
from datetime import UTC
from datetime import datetime as dt
from pathlib import Path

import requests
from bs4 import BeautifulSoup

# from lookup_theatres import print_xml

TIME_FORMAT_STR = "%m/%d/%Y %I:%M:%S %p"

def _str_to_date(str: str) -> dt:
    return dt.strptime(str, TIME_FORMAT_STR)  # noqa: DTZ007

def _get_current_time() -> str:
    return dt.now(UTC).strftime(TIME_FORMAT_STR) # sitemap generation timestamp is in utc

def get_sitemap(max_retries:int=5):
    for attempt in range(max_retries):
        try:
            response = requests.get("https://www.fandango.com/sitemap-theaters-01.xml")
            response.raise_for_status()

            break

        except requests.exceptions.HTTPError:
            print(f"Something went wrong. Retrying in {5*attempt} seconds")
            time.sleep(20 + attempt*5)
            continue
    
    if response.status_code != 200:
        raise Exception("Could not get sitemap")  # noqa: TRY002
    
    sitemap_str = response.text
    sitemap = ET.fromstring(sitemap_str)
    
    # clean up STUPID NAMESPACES
    for e in sitemap.iter():
        if "{" in e.tag:
            e.tag = e.tag.split("}", 1)[1]

    metadata = { 
        ["last_updated", "num_theatres"][i]: metadata_field.split(": ")[1]
        for i, metadata_field in enumerate(sitemap_str
            .split("<!-- ** ")[1]
            .split(" ** -->")[0]
            .split(", ")[:2]
        )
    }

    return sitemap, metadata

def pull_theatre_data(html):
    soup = BeautifulSoup(html, "html.parser")

    return json.loads(soup.find("script", type="application/ld+json").text)

def render_progress_bar(i:int, total:int, width:int=20):
    ratio = i/total
    filled = int(width*ratio)
    return f"[{"="*(filled) + " "*(width-filled)}] {int(100*ratio)}% ({i}/{total})"

class SyncDatabase:
    def __init__(self):
        self.json_path = Path(__file__).parent / "fandango_theatres.json"

        with open(self.json_path) as db:
            self.db_data = json.load(db)

    def run(self, force_update=False):
        print("Loading sitemap...", end=" ")
        self.sitemap, self.sitemap_metadata = get_sitemap()
        print("Complete")

        if self.is_out_of_date() or force_update:
            print("Database is out of date. Proceeding with update.")
            self.start_time = dt.now()  # noqa: DTZ005

            self.get_new_theatres()
            self.update_database()

            print(f"Database update complete in {dt.now()-self.start_time}")  # noqa: DTZ005
        else:
            print("Database is up to date.")
        
    def is_out_of_date(self) -> bool:
        return (
            _str_to_date(self.sitemap_metadata["last_updated"]) > 
            _str_to_date(self.db_data["last_updated"])
        )

    def get_new_theatres(self):
        print("Getting new urls...", end=" ")
        self.sitemap_urls = {url.find("loc").text for url in self.sitemap}
        print("Complete")

        self.new_theatres = {}

        num_theatres = int(self.sitemap_metadata["num_theatres"])
        print("Loading theatre data...")
        print(render_progress_bar(0, num_theatres), end="\r")
        for i, url in enumerate(self.sitemap_urls):
            response = requests.get(url)

            if response.status_code == 200:
                data = pull_theatre_data(response.text)
                data.pop("url")

                self.new_theatres[url] = data

            print(render_progress_bar(i, num_theatres), end="\r")

        print("\nTheatre loading complete.")

    def get_theatre_chains(self):
        self.theatre_chains = {}

        num_theatres = len(self.new_theatres)
        print("Compiling list of theatre chains...")
        print(render_progress_bar(0, num_theatres), end="\r")
        for i, theatre_url in enumerate(self.new_theatres):
            theatre_chain = self.db_data["theatres"][theatre_url]["branchCode"]
            try:
                self.theatre_chains[theatre_chain] += 1
            except KeyError:
                self.theatre_chains[theatre_chain] = 1

            print(render_progress_bar(i+1, num_theatres), end="\r")

        self.theatre_chains= dict(sorted(
            self.theatre_chains.items(),
            key=lambda chain: chain[1],
            reverse=True
        ))

        print("Complete.")

    def update_database(self):
        print("Constructing new database...", end=" ")
        self.new_db = {
            "last_updated": _get_current_time(),
            "num_theatres": len(self.new_theatres),
            "theatres": self.new_theatres,
            "theatre_chains": self.theatre_chains
        }
        print("Complete")

        print("Writing database to file...")
        with open(self.json_path, "w") as db:
            json.dump(self.new_db, db, indent=4)
        
        print("Complete.")

if __name__ == "__main__":
    sync = SyncDatabase()

    ## GET THEATRE CHAINS ONLY
    # sync.new_theatres = sync.db_data["theatres"]
    # sync.get_theatre_chains()
    # print("Theatres chains:")
    # print(sync.theatre_chains)
    # if 'y' in input("Type y to update database, Enter to cancel: ").lower():
    #     sync.update_database()

    sync.run()
