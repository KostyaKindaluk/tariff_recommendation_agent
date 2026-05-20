from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

USERS_CSV = DATA_DIR / "users.csv"
CONSUMPTION_CSV = DATA_DIR / "consumption.csv"
AGENT_MEMORY_CSV = DATA_DIR / "agent_memory.csv"
GENERATOR_MEMORY_CSV = DATA_DIR / "data_generator_memory.csv"

DATETIME_FORMAT = "%Y-%m-%d %H:%M:%S"

DEFAULT_ANALYSIS_VALUE = 10
DEFAULT_ANALYSIS_UNIT = "секунд"
DEFAULT_ROWS_PER_USER_PER_SECOND = 1
MIN_SAVING_PERCENT = 5.0

NIGHT_START_HOUR = 23
NIGHT_END_HOUR = 7
PEAK_START_HOUR = 17
PEAK_END_HOUR = 23

TIME_UNITS_TO_SECONDS = {
    "секунд": 1,
    "хвилин": 60,
    "годин": 3600,
}

DEFAULT_USERS = [
    {"user_id": "U001", "full_name": "Іван Петренко", "current_tariff": "standard"},
    {"user_id": "U002", "full_name": "Олена Коваль", "current_tariff": "standard"},
    {"user_id": "U003", "full_name": "Андрій Мельник", "current_tariff": "standard"},
    {"user_id": "U004", "full_name": "Марія Шевченко", "current_tariff": "standard"},
    {"user_id": "U005", "full_name": "Дмитро Бондар", "current_tariff": "standard"},
]

DEFAULT_TARGET_TARIFFS = {
    "U001": "standard",
    "U002": "day_night",
    "U003": "peak_aware",
    "U004": "day_night",
    "U005": "peak_aware",
}
