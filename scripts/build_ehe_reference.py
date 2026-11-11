"""Build Data/reference/ehe_phase1.csv from the official HHS list.

Names below are transcribed from the HHS/HIV.gov one-page list
  https://files.hiv.gov/s3fs-public/Ending-the-HIV-Epidemic-Counties-and-Territories.pdf  ("UPDATED 2/7/19")
cross-checked against the archived HIV.gov jurisdictions page
  https://webarchive.library.unt.edu/web/20201218042428/https://www.hiv.gov/federal-response/ending-the-hiv-epidemic/jurisdictions
(both accessed 2026-11-11). The PDF's text layer drops the single Massachusetts entry; "Suffolk County" comes from the
archived page. The archived page spells "San Bernadino"; the PDF's "San Bernardino" is used.
FIPS codes are NOT typed here: each name is resolved by exact match against the 2020 Census county file.
"""
from pathlib import Path
import geopandas as gpd
import pandas as pd

ROOT = Path(__file__).parents[1]
COUNTIES = {
    "Arizona": ["Maricopa County"],
    "California": ["Alameda County", "Los Angeles County", "Orange County", "Riverside County", "Sacramento County",
                   "San Bernardino County", "San Diego County", "San Francisco County"],
    "Florida": ["Broward County", "Duval County", "Hillsborough County", "Miami-Dade County", "Orange County",
                "Palm Beach County", "Pinellas County"],
    "Georgia": ["Cobb County", "DeKalb County", "Fulton County", "Gwinnett County"],
    "Illinois": ["Cook County"],
    "Indiana": ["Marion County"],
    "Louisiana": ["East Baton Rouge Parish", "Orleans Parish"],
    "Maryland": ["Baltimore City", "Montgomery County", "Prince George's County"],
    "Massachusetts": ["Suffolk County"],
    "Michigan": ["Wayne County"],
    "Nevada": ["Clark County"],
    "New Jersey": ["Essex County", "Hudson County"],
    "New York": ["Bronx County", "Kings County", "New York County", "Queens County"],
    "North Carolina": ["Mecklenburg County"],
    "Ohio": ["Cuyahoga County", "Franklin County", "Hamilton County"],
    "Pennsylvania": ["Philadelphia County"],
    "Tennessee": ["Shelby County"],
    "Texas": ["Bexar County", "Dallas County", "Harris County", "Tarrant County", "Travis County"],
    "Washington": ["King County"],
}
DISTRICT = ("District of Columbia", "District of Columbia")     # listed as "Washington, DC"
MUNICIPIO = ("Puerto Rico", "San Juan Municipio")
STATES = ["Alabama", "Arkansas", "Kentucky", "Mississippi", "Missouri", "Oklahoma", "South Carolina"]

cb = gpd.read_file(f"zip://{ROOT}/Data/reference/cb_2020_us_county_20m.zip", ignore_geometry=True)
cb["key"] = cb.STATE_NAME.str.lower() + "|" + cb.NAMELSAD.str.lower()
look = cb.set_index("key")
assert look.index.is_unique

def fips(state, name):
    return look.loc[f"{state}|{name}".lower(), "GEOID"]          # KeyError if the name does not match exactly

rows = [{"fips": fips(s, n), "name": f"{n}, {s}", "type": "county"} for s, names in COUNTIES.items() for n in names]
rows.append({"fips": fips(*DISTRICT), "name": "Washington, DC", "type": "district"})
rows.append({"fips": fips(*MUNICIPIO), "name": "San Juan Municipio, Puerto Rico", "type": "municipio"})
st = cb.drop_duplicates("STATE_NAME").set_index("STATE_NAME").STATEFP
rows += [{"fips": st[s] + "000", "name": s, "type": "state"} for s in STATES]
out = pd.DataFrame(rows)
assert out.type.value_counts().to_dict() == {"county": 48, "state": 7, "district": 1, "municipio": 1} and out.fips.is_unique
out.to_csv(ROOT / "Data/reference/ehe_phase1.csv", index=False)
print(out.type.value_counts().to_dict()); print(out.to_string())
