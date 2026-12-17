"""Built-in starting points for big destinations, used whenever the AI suggestions are unavailable.

For each country or state:  gateway = the best city to land in or start from (usually the capital or the city with the
main airport), inside = well-known places to base a stay in, neighbours = bordering states (states only).
This is a small, hand-checked list of popular destinations, not a complete one. Anything not listed simply has no
built-in suggestions (the traveller can still type a city).
"""

from typing import Any, Dict, List, Optional, Tuple


# Reference (lat, lng) coordinates for built-in gateway cities, inside places, and states so
# Step 1 distance indicators and Nearby/Farther filtering work with zero external API calls.
PLACE_COORDS: Dict[str, Tuple[float, float]] = {
    # Japan
    "tokyo": (35.6762, 139.6503), "kyoto": (35.0116, 135.7681), "osaka": (34.6937, 135.5023),
    "hiroshima": (34.3853, 132.4553), "nara": (34.6851, 135.8048), "hakone": (35.2324, 139.1069),
    # Italy
    "rome": (41.9028, 12.4964), "florence": (43.7696, 11.2558), "venice": (45.4408, 12.3155),
    "milan": (45.4642, 9.1900), "naples": (40.8518, 14.2681), "bologna": (44.4949, 11.3426),
    "amalfi": (40.6340, 14.6027),
    # France
    "paris": (48.8566, 2.3522), "nice": (43.7102, 7.2620), "lyon": (45.7640, 4.8357),
    "marseille": (43.2965, 5.3698), "bordeaux": (44.8378, -0.5792), "strasbourg": (48.5734, 7.7521),
    # Spain
    "madrid": (40.4168, -3.7038), "barcelona": (41.3874, 2.1686), "seville": (37.3891, -5.9845),
    "valencia": (39.4699, -0.3763), "granada": (37.1773, -3.5986), "bilbao": (43.2630, -2.9350),
    # Germany
    "berlin": (52.5200, 13.4050), "munich": (48.1351, 11.5820), "frankfurt": (50.1109, 8.6821),
    "hamburg": (53.5511, 9.9937), "cologne": (50.9375, 6.9603), "dresden": (51.0504, 13.7373),
    # UK
    "london": (51.5074, -0.1278), "edinburgh": (55.9533, -3.1883), "manchester": (53.4808, -2.2426),
    "bath": (51.3758, -2.3599), "york": (53.9591, -1.0815), "liverpool": (53.4084, -2.9916),
    # Switzerland
    "zurich": (47.3769, 8.5417), "lucerne": (47.0502, 8.3093), "interlaken": (46.6863, 7.8632),
    "geneva": (46.2044, 6.1432), "zermatt": (46.0207, 7.7491), "bern": (46.9480, 7.4474),
    # Netherlands
    "amsterdam": (52.3676, 4.9041), "rotterdam": (51.9244, 4.4777), "utrecht": (52.0907, 5.1214),
    "the hague": (52.0705, 4.3007), "delft": (52.0116, 4.3571),
    # Portugal
    "lisbon": (38.7223, -9.1393), "porto": (41.1579, -8.6291), "sintra": (38.8029, -9.3817),
    "faro": (37.0194, -7.9322), "coimbra": (40.2033, -8.4103),
    # Greece
    "athens": (37.9838, 23.7275), "santorini": (36.3932, 25.4615), "mykonos": (37.4467, 25.3289),
    "thessaloniki": (40.6401, 22.9444), "heraklion": (35.3387, 25.1442),
    # Turkey
    "istanbul": (41.0082, 28.9784), "antalya": (36.8969, 30.7133), "izmir": (38.4237, 27.1428),
    "ankara": (39.9334, 32.8597), "bodrum": (37.0344, 27.4305),
    # Austria & Czech Republic
    "vienna": (48.2082, 16.3738), "salzburg": (47.8095, 13.0550), "innsbruck": (47.2692, 11.4041),
    "hallstatt": (47.5622, 13.6493), "graz": (47.0707, 15.4395),
    "prague": (50.0755, 14.4378), "brno": (49.1951, 16.6068), "cesky krumlov": (48.8127, 14.3175),
    "karlovy vary": (50.2318, 12.8712),
    # Southeast Asia & UAE
    "bangkok": (13.7563, 100.5018), "phuket": (7.8804, 98.3923), "chiang mai": (18.7883, 98.9853),
    "krabi": (8.0863, 98.9063), "pattaya": (12.9236, 100.8825),
    "kuala lumpur": (3.1390, 101.6869), "penang": (5.4164, 100.3327), "langkawi": (6.3500, 99.8000),
    "malacca": (2.1896, 102.2501),
    "jakarta": (-6.2088, 106.8456), "denpasar": (-8.6705, 115.2126), "yogyakarta": (-7.7956, 110.3695),
    "bandung": (-6.9175, 107.6191),
    "hanoi": (21.0278, 105.8342), "ho chi minh city": (10.8231, 106.6297), "da nang": (16.0544, 108.2022),
    "hoi an": (15.8801, 108.3380), "hue": (16.4637, 107.5909),
    "dubai": (25.2048, 55.2708), "abu dhabi": (24.4539, 54.3773), "sharjah": (25.3463, 55.4209),
    # Americas, Oceania, Africa, South Asia
    "new york": (40.7128, -74.0060), "washington": (38.9072, -77.0369), "los angeles": (34.0522, -118.2437),
    "san francisco": (37.7749, -122.4194), "las vegas": (36.1699, -115.1398), "chicago": (41.8781, -87.6298),
    "miami": (25.7617, -80.1918),
    "toronto": (43.6532, -79.3832), "vancouver": (49.2827, -123.1207), "montreal": (45.5017, -73.5673),
    "ottawa": (45.4215, -75.6972), "quebec city": (46.8139, -71.2080), "calgary": (51.0447, -114.0719),
    "sydney": (-33.8688, 151.2093), "melbourne": (-37.8136, 144.9631), "brisbane": (-27.4698, 153.0251),
    "cairns": (-16.9186, 145.7781), "perth": (-31.9505, 115.8605),
    "auckland": (-36.8485, 174.7633), "queenstown": (-45.0312, 168.6626), "wellington": (-41.2865, 174.7762),
    "christchurch": (-43.5321, 172.6362), "rotorua": (-38.1368, 176.2497),
    "cairo": (30.0444, 31.2357), "luxor": (25.6872, 32.6396), "aswan": (24.0889, 32.8998),
    "alexandria": (31.2001, 29.9187), "sharm el sheikh": (27.9158, 34.3300),
    "marrakech": (31.6295, -7.9811), "casablanca": (33.5731, -7.5898), "fez": (34.0181, -5.0078),
    "chefchaouen": (35.1688, -5.2636), "rabat": (34.0209, -6.8416),
    "johannesburg": (-26.2041, 28.0473), "cape town": (-33.9249, 18.4241), "durban": (-29.8587, 31.0218),
    "colombo": (6.9271, 79.8612), "kandy": (7.2906, 80.6337), "galle": (6.0535, 80.2210), "ella": (6.8667, 81.0466),
    "kathmandu": (27.7172, 85.3240), "pokhara": (28.2096, 83.9856), "chitwan": (27.5291, 84.3542), "lumbini": (27.4833, 83.2767),
    "male": (4.1755, 73.5093),
    "mexico city": (19.4326, -99.1332), "cancun": (21.1619, -86.8515), "guadalajara": (20.6597, -103.3496), "oaxaca": (17.0732, -96.7266),
    # India (cities & states)
    "new delhi": (28.6139, 77.2090), "delhi": (28.6139, 77.2090), "mumbai": (19.0760, 72.8777),
    "jaipur": (26.9124, 75.7873), "agra": (27.1767, 78.0081), "kochi": (9.9312, 76.2673),
    "varanasi": (25.3176, 82.9739), "bengaluru": (12.9716, 77.5946), "udaipur": (24.5854, 73.7125),
    "jodhpur": (26.2389, 73.0243), "jaisalmer": (26.9157, 70.9083), "pushkar": (26.4897, 74.5511),
    "bikaner": (28.0229, 73.3119), "munnar": (10.0889, 77.0595), "alleppey": (9.4981, 76.3388),
    "thekkady": (9.6031, 77.1615), "kovalam": (8.4004, 76.9787), "kozhikode": (11.2588, 75.7804),
    "chandigarh": (30.7333, 76.7794), "shimla": (31.1048, 77.1734), "manali": (32.2432, 77.1892),
    "dharamshala": (32.2190, 76.3234), "kullu": (31.9579, 77.1095), "dalhousie": (32.5387, 75.9710),
    "dehradun": (30.3165, 78.0322), "rishikesh": (30.0869, 78.2676), "haridwar": (29.9457, 78.1642),
    "mussoorie": (30.4598, 78.0644), "nainital": (29.3919, 79.4542), "pune": (18.5204, 73.8567),
    "nashik": (19.9975, 73.7898), "aurangabad": (19.8762, 75.3433), "chennai": (13.0827, 80.2707),
    "madurai": (9.9252, 78.1198), "ooty": (11.4102, 76.6950), "kanyakumari": (8.0883, 77.5385),
    "coimbatore": (11.0168, 76.9558), "mysuru": (12.2958, 76.6394), "hampi": (15.3350, 76.4600),
    "coorg": (12.3375, 75.8069), "gokarna": (14.5479, 74.3188), "udupi": (13.3409, 74.7421),
    "lucknow": (26.8467, 80.9462), "ayodhya": (26.7922, 82.1998), "prayagraj": (25.4358, 81.8463),
    "mathura": (27.4924, 77.6737), "ahmedabad": (23.0225, 72.5714), "vadodara": (22.3072, 73.1812),
    "bhuj": (23.2420, 69.6669), "dwarka": (22.2442, 68.9685), "somnath": (20.8880, 70.4012),
    "kolkata": (22.5726, 88.3639), "darjeeling": (27.0410, 88.2663), "siliguri": (26.7271, 88.3953),
    "amritsar": (31.6340, 74.8723), "patiala": (30.3398, 76.3869), "ludhiana": (30.9010, 75.8573),
    "jalandhar": (31.3260, 75.5762), "bhopal": (23.2599, 77.4126), "indore": (22.7196, 75.8577),
    "gwalior": (26.2183, 78.1828), "khajuraho": (24.8318, 79.9199), "ujjain": (23.1765, 75.7885),
    "jabalpur": (23.1815, 79.9864), "bagdogra": (26.6812, 88.3286), "gangtok": (27.3389, 88.6065),
    "bhubaneswar": (20.2961, 85.8245), "puri": (19.8135, 85.8312), "konark": (19.8876, 86.0945),
    "cuttack": (20.4625, 85.8830), "guwahati": (26.1445, 91.7362), "jorhat": (26.7509, 94.2037),
    "tezpur": (26.6528, 92.7926), "goa": (15.2993, 74.1240),
    # Indian state centroids (for neighbouring state chips)
    "rajasthan": (27.0238, 74.2179), "gujarat": (22.2587, 71.1924), "madhya pradesh": (22.9734, 78.6569),
    "haryana": (29.0588, 76.0856), "punjab": (31.1471, 75.3412), "uttar pradesh": (26.8467, 80.9462),
    "tamil nadu": (11.1271, 78.6569), "karnataka": (15.3173, 75.7139), "kerala": (10.8505, 76.2711),
    "uttarakhand": (30.0668, 79.0193), "himachal pradesh": (31.1048, 77.1734),
    "jammu and kashmir": (33.7782, 76.5762), "maharashtra": (19.7515, 75.7139),
    "andhra pradesh": (15.9129, 79.7400), "bihar": (25.0961, 85.3131), "sikkim": (27.5330, 88.5122),
    "odisha": (20.9517, 85.0985), "assam": (26.2006, 92.9376), "jharkhand": (23.6102, 85.2799),
    "chhattisgarh": (21.2787, 81.8661), "west bengal": (22.9868, 87.8550),
    "meghalaya": (25.4670, 91.3662), "arunachal pradesh": (28.2180, 94.7278),
}


def coords_for(name: Optional[str]) -> Optional[Tuple[float, float]]:
    """Return (lat, lng) for a known city/state name, or None if not in the built-in table."""
    if not name:
        return None
    key = " ".join(str(name).split(",")[0].lower().split())
    return PLACE_COORDS.get(key)


def _p(*pairs: str) -> List[Dict[str, str]]:
    """_p("Florence|Art and Renaissance", "Venice|Canals") -> [{'name':..., 'note':...}]"""
    out = []
    for item in pairs:
        name, _, note = item.partition("|")
        out.append({"name": name, "note": note})
    return out


COUNTRIES: Dict[str, Dict[str, Any]] = {
    "italy": {"gateway": "Rome", "note": "capital", "inside": _p("Florence|Art and Renaissance", "Venice|Canals and islands", "Milan|Fashion and the Duomo", "Naples|Pizza and Pompeii nearby", "Bologna|Food capital", "Amalfi|Coast and sea views")},
    "france": {"gateway": "Paris", "note": "capital", "inside": _p("Nice|French Riviera", "Lyon|Food and old town", "Marseille|Port city", "Bordeaux|Wine country", "Strasbourg|Half-timbered old town")},
    "spain": {"gateway": "Madrid", "note": "capital", "inside": _p("Barcelona|Gaudi and beaches", "Seville|Flamenco and palaces", "Valencia|City of Arts and Sciences", "Granada|The Alhambra", "Bilbao|Guggenheim and pintxos")},
    "germany": {"gateway": "Berlin", "note": "capital", "inside": _p("Munich|Bavaria and beer halls", "Frankfurt|Skyline and old town", "Hamburg|Harbour city", "Cologne|The great cathedral", "Dresden|Baroque old town")},
    "united kingdom": {"gateway": "London", "note": "capital", "inside": _p("Edinburgh|Castle and old town", "Manchester|Music and football", "Bath|Roman baths", "York|Medieval walls", "Liverpool|The Beatles and docks")},
    "switzerland": {"gateway": "Zurich", "note": "main airport (capital is Bern)", "inside": _p("Lucerne|Lake and old bridges", "Interlaken|Alps adventures", "Geneva|Lake and old town", "Zermatt|Matterhorn views", "Bern|Capital old town")},
    "netherlands": {"gateway": "Amsterdam", "note": "capital", "inside": _p("Rotterdam|Modern architecture", "Utrecht|Canals and towers", "The Hague|Courts and the coast", "Delft|Blue pottery")},
    "portugal": {"gateway": "Lisbon", "note": "capital", "inside": _p("Porto|Port wine and riverside", "Sintra|Fairytale palaces", "Faro|Algarve beaches", "Coimbra|Historic university")},
    "greece": {"gateway": "Athens", "note": "capital", "inside": _p("Santorini|Sunsets and white villages", "Mykonos|Beaches and nightlife", "Thessaloniki|Food and history", "Heraklion|Crete and Knossos")},
    "turkey": {"gateway": "Istanbul", "note": "main airport (capital is Ankara)", "inside": _p("Antalya|Beaches and old town", "Izmir|Aegean coast", "Ankara|Capital and museums", "Bodrum|Harbour and castle")},
    "austria": {"gateway": "Vienna", "note": "capital", "inside": _p("Salzburg|Mozart and the Alps", "Innsbruck|Mountains in the city", "Hallstatt|Lakeside village", "Graz|Old town")},
    "czech republic": {"gateway": "Prague", "note": "capital", "inside": _p("Brno|Students and castles", "Cesky Krumlov|Storybook town", "Karlovy Vary|Spa town")},
    "japan": {"gateway": "Tokyo", "note": "capital", "inside": _p("Kyoto|Temples and geisha lanes", "Osaka|Street food", "Hiroshima|Peace Memorial", "Nara|Deer and big Buddha", "Hakone|Hot springs and Mount Fuji views")},
    "thailand": {"gateway": "Bangkok", "note": "capital", "inside": _p("Phuket|Beaches", "Chiang Mai|Temples and mountains", "Krabi|Cliffs and islands", "Pattaya|Beach resort")},
    "malaysia": {"gateway": "Kuala Lumpur", "note": "capital", "inside": _p("Penang|Street food and heritage", "Langkawi|Island beaches", "Malacca|Historic port town")},
    "indonesia": {"gateway": "Jakarta", "note": "capital", "inside": _p("Denpasar|Gateway to Bali", "Yogyakarta|Temples and culture", "Bandung|Hills and tea")},
    "vietnam": {"gateway": "Hanoi", "note": "capital", "inside": _p("Ho Chi Minh City|Busy southern hub", "Da Nang|Beaches and bridges", "Hoi An|Lantern old town", "Hue|Imperial city")},
    "united arab emirates": {"gateway": "Dubai", "note": "main airport (capital is Abu Dhabi)", "inside": _p("Abu Dhabi|Grand Mosque", "Sharjah|Museums and culture")},
    "united states": {"gateway": "New York", "note": "main gateway (capital is Washington)", "inside": _p("Washington|Capital and museums", "Los Angeles|Hollywood and beaches", "San Francisco|Golden Gate", "Las Vegas|Shows and desert trips", "Chicago|Architecture", "Miami|Beaches and nightlife")},
    "canada": {"gateway": "Toronto", "note": "main airport (capital is Ottawa)", "inside": _p("Vancouver|Mountains and sea", "Montreal|French-style city", "Ottawa|Capital", "Quebec City|Old walled town", "Calgary|Gateway to the Rockies")},
    "australia": {"gateway": "Sydney", "note": "main airport (capital is Canberra)", "inside": _p("Melbourne|Coffee and street art", "Brisbane|Sunny river city", "Cairns|Gateway to the Reef", "Perth|West coast beaches")},
    "new zealand": {"gateway": "Auckland", "note": "main airport", "inside": _p("Queenstown|Adventure capital", "Wellington|Capital by the harbour", "Christchurch|South Island hub", "Rotorua|Geysers and Maori culture")},
    "egypt": {"gateway": "Cairo", "note": "capital", "inside": _p("Luxor|Temples and tombs", "Aswan|Nile and Nubian villages", "Alexandria|Mediterranean coast", "Sharm El Sheikh|Red Sea diving")},
    "morocco": {"gateway": "Marrakech", "note": "main tourist airport (capital is Rabat)", "inside": _p("Casablanca|Big coastal city", "Fez|Old medina", "Chefchaouen|The blue town", "Rabat|Capital")},
    "south africa": {"gateway": "Johannesburg", "note": "main airport", "inside": _p("Cape Town|Table Mountain and coast", "Durban|Warm beaches")},
    "sri lanka": {"gateway": "Colombo", "note": "main airport", "inside": _p("Kandy|Temple of the Tooth", "Galle|Fort and beaches", "Ella|Hills and tea trains")},
    "nepal": {"gateway": "Kathmandu", "note": "capital", "inside": _p("Pokhara|Lake and mountain views", "Chitwan|Jungle safaris", "Lumbini|Birthplace of Buddha")},
    "maldives": {"gateway": "Male", "note": "capital", "inside": []},
    "mexico": {"gateway": "Mexico City", "note": "capital", "inside": _p("Cancun|Beaches", "Guadalajara|Tequila country", "Oaxaca|Food and crafts")},
    "india": {"gateway": "New Delhi", "note": "capital", "inside": _p("Mumbai|Film city and sea front", "Jaipur|Forts and palaces", "Agra|The Taj Mahal", "Kochi|Backwaters gateway", "Varanasi|Ghats on the Ganges", "Bengaluru|Gardens and cafes")},
}

STATES: Dict[str, Dict[str, Any]] = {
    "rajasthan": {"gateway": "Jaipur", "note": "capital", "inside": _p("Udaipur|Lakes and palaces", "Jodhpur|The blue city", "Jaisalmer|Golden fort and desert", "Pushkar|Holy lake and camel fair", "Bikaner|Forts and camels"), "neighbours": ["Gujarat", "Madhya Pradesh", "Haryana", "Punjab", "Uttar Pradesh"]},
    "kerala": {"gateway": "Kochi", "note": "main airport", "inside": _p("Munnar|Tea hills", "Alleppey|Backwater houseboats", "Thekkady|Spice and wildlife", "Kovalam|Beach", "Kozhikode|Old spice port"), "neighbours": ["Tamil Nadu", "Karnataka"]},
    "himachal pradesh": {"gateway": "Chandigarh", "note": "nearest big airport", "inside": _p("Shimla|Hill station", "Manali|Mountains and snow", "Dharamshala|Monasteries and views", "Kullu|Valley and rafting", "Dalhousie|Quiet hill town"), "neighbours": ["Uttarakhand", "Punjab", "Jammu and Kashmir"]},
    "uttarakhand": {"gateway": "Dehradun", "note": "capital", "inside": _p("Rishikesh|Yoga and rafting", "Haridwar|Ganga aarti", "Mussoorie|Hill station", "Nainital|Lake town"), "neighbours": ["Himachal Pradesh", "Uttar Pradesh"]},
    "maharashtra": {"gateway": "Mumbai", "note": "capital", "inside": _p("Pune|Forts and food", "Nashik|Wine and temples", "Aurangabad|Ajanta and Ellora caves"), "neighbours": ["Gujarat", "Madhya Pradesh", "Karnataka", "Goa"]},
    "tamil nadu": {"gateway": "Chennai", "note": "capital", "inside": _p("Madurai|Meenakshi temple", "Ooty|Hill station", "Kanyakumari|Southern tip", "Coimbatore|Gateway to the Nilgiris"), "neighbours": ["Kerala", "Karnataka", "Andhra Pradesh"]},
    "karnataka": {"gateway": "Bengaluru", "note": "capital", "inside": _p("Mysuru|Palace city", "Hampi|Ancient ruins", "Coorg|Coffee hills", "Gokarna|Quiet beaches", "Udupi|Temples and food"), "neighbours": ["Goa", "Kerala", "Tamil Nadu", "Andhra Pradesh", "Maharashtra"]},
    "uttar pradesh": {"gateway": "Lucknow", "note": "capital", "inside": _p("Varanasi|Ghats on the Ganges", "Agra|The Taj Mahal", "Ayodhya|Temple town", "Prayagraj|Where rivers meet", "Mathura|Krishna's birthplace"), "neighbours": ["Uttarakhand", "Madhya Pradesh", "Rajasthan", "Bihar", "Delhi"]},
    "gujarat": {"gateway": "Ahmedabad", "note": "main airport", "inside": _p("Vadodara|Palaces", "Bhuj|Kutch and the white desert", "Dwarka|Holy coastal town", "Somnath|Seaside temple"), "neighbours": ["Rajasthan", "Maharashtra", "Madhya Pradesh"]},
    "west bengal": {"gateway": "Kolkata", "note": "capital", "inside": _p("Darjeeling|Tea and mountain views", "Siliguri|Gateway to the hills"), "neighbours": ["Sikkim", "Odisha", "Bihar", "Assam", "Jharkhand"]},
    "punjab": {"gateway": "Amritsar", "note": "main airport", "inside": _p("Patiala|Royal heritage", "Ludhiana|Food and markets", "Jalandhar|Sports town"), "neighbours": ["Haryana", "Himachal Pradesh", "Rajasthan", "Jammu and Kashmir"]},
    "madhya pradesh": {"gateway": "Bhopal", "note": "capital", "inside": _p("Indore|Street food", "Gwalior|Fort", "Khajuraho|Temple carvings", "Ujjain|Holy city", "Jabalpur|Marble rocks"), "neighbours": ["Rajasthan", "Gujarat", "Maharashtra", "Uttar Pradesh", "Chhattisgarh"]},
    "sikkim": {"gateway": "Bagdogra", "note": "nearest airport", "inside": _p("Gangtok|Capital and monasteries"), "neighbours": ["West Bengal"]},
    "odisha": {"gateway": "Bhubaneswar", "note": "capital", "inside": _p("Puri|Jagannath temple and beach", "Konark|Sun temple", "Cuttack|Silver filigree"), "neighbours": ["West Bengal", "Andhra Pradesh", "Chhattisgarh", "Jharkhand"]},
    "assam": {"gateway": "Guwahati", "note": "main airport", "inside": _p("Jorhat|Tea gardens", "Tezpur|Hills and river"), "neighbours": ["Meghalaya", "West Bengal", "Arunachal Pradesh"]},
}


def static_scope(kind: str, name: str) -> Optional[Dict[str, Any]]:
    """AI-shaped fallback: {'gateway', 'gateway_note', 'inside': [...], 'neighbours': [...]} or None when not listed."""
    table = COUNTRIES if kind == "country" else STATES if kind == "state" else None
    if table is None:
        return None
    entry = table.get(" ".join(name.split(",")[0].lower().split()))
    if not entry:
        return None
    return {
        "gateway": entry["gateway"],
        "gateway_note": entry.get("note", ""),
        "inside": entry.get("inside", []),
        "neighbours": [{"name": n, "note": ""} for n in entry.get("neighbours", [])],
    }
