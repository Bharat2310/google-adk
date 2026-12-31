MODEL = "gemini-3.5-flash-lite"  # change the model here

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"]

PROTEIN_WORDS = ("paneer", "dal", "chaap", "soya", "rajma", "chole",
                 "egg", "chicken", "raita", "sprout")

# Words and prices used to ignore sides (roti, raita...) when picking main meals
SIDE_WORDS = ("roti", "naan", "kulcha", "raita", "papad", "salad", "chutney", "rice")
MIN_MEAL_PRICE = 90

# (minimum count, % discount). Illustrative, not real Swiggy offers.
POOL_TIERS = [(10, 15), (5, 10), (3, 5), (1, 0)]
EVENT_TIERS = [(100, 15), (50, 10), (20, 5), (1, 0)]


# Caching of Swiggy menu and restaurant results
CACHE_TTL_SECONDS = 15 * 60   # how long a cached result stays valid
CACHE_MAX_ENTRIES = 50
CACHE_FILE = None             # e.g. "swiggy_cache.json" to keep the cache between restarts