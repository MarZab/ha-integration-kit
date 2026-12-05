"""Constants of Pantry."""

from typing import Final, TypedDict


class Shelf(TypedDict):
    name: str
    jars: dict[str, int]


DOMAIN: Final = "pantry"
TITLE: Final = "Pantry"
SHELVES: Final[dict[str, Shelf]] = {
    "jams": {"name": "Jams", "jars": {"Apricot": 4, "Plum": 2, "Fig": 1}},
    "spices": {"name": "Spices", "jars": {"Paprika": 1, "Cumin": 0, "Pepper": 3}},
    "pickles": {"name": "Pickles", "jars": {"Gherkins": 6}},
}

# Options (config_flow.py)
CONF_SHELVES: Final = "shelves"
CONF_SHOW_EMPTY: Final = "show_empty"
CONF_LOW: Final = "low"
CONF_LOW_JARS: Final = "low_jars"
DEFAULT_LOW_JARS: Final = 2
