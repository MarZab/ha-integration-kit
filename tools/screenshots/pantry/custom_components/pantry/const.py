"""Constants of Pantry."""

from typing import Final

DOMAIN: Final = "pantry"
TITLE: Final = "Pantry"
SHELVES: Final = {
    "jams": {"name": "Jams", "jars": {"Apricot": 4, "Plum": 2, "Fig": 1}},
    "spices": {"name": "Spices", "jars": {"Paprika": 1, "Cumin": 0, "Pepper": 3}},
    "pickles": {"name": "Pickles", "jars": {"Gherkins": 6}},
}
