# 18 categorie (stabili) + un subset "essentials" (10) per 15-min city

CATEGORIES = {
    # --- Essentials core
    "Groceries": {
        "shop": {
            "supermarket","convenience","greengrocer","bakery","butcher","deli",
            "farm","alcohol","beverages"  # se vuoi puoi togliere alcohol
        },
        "amenity": {"marketplace"},
    },
    "Healthcare": {
    "amenity": {"hospital","clinic","doctors","dentist","pharmacy","veterinary"},
    # OSM healthcare=* (spesso usato al posto di amenity=doctors/clinic ecc.)
    "healthcare": {
        "doctor","dentist","clinic","hospital","pharmacy",
        "physiotherapist","psychotherapist","psychologist",
        "optometrist","midwife","nurse"
        },
    },
    "Education": {
        "amenity": {"school","university","college"},
    },
    "Childcare": {
        "amenity": {"kindergarten","childcare","nursery"},
    },
    "Civic services": {
        "amenity": {
            "townhall","courthouse","police","fire_station","post_office",
            "embassy","community_centre","social_facility"
        },
        "place_of_worship": {"*"},  # gestito a parte (religion != null)
    },
    "Daily services": {
    "shop": {
        "hairdresser","beauty","barber",
        "laundry","dry_cleaning",
        "chemist","copyshop",
        "cosmetics","perfumery",

        # NEW (copertura urbana tipica)
        "newsagent","stationery","tobacco","kiosk","variety_store"
    },
    "amenity": {
        "bank","atm","bureau_de_change",
        "post_office","post_box","parcel_locker"
    },
    "office": {"insurance","estate_agent","lawyer","notary","accountant"},
    "craft": {"tailor","shoemaker","locksmith","key_cutter","watchmaker"}
    },
    "Transport": {
        "public_transport": {"platform","stop_position","station"},
        "railway": {"station","halt","tram_stop","subway_entrance"},
        "amenity": {"bus_station","ferry_terminal","taxi"},
    },
    "Parks & green": {
        "leisure": {"park","garden","playground","recreation_ground"}, #escludiamo nature_reserve per i colli, che non è verde urbano propriamente detto. sono accessibili ma non "in città"
        "landuse": {"village_green"},
    },
    "Sport & fitness": {
        "leisure": {"fitness_centre","sports_centre","pitch","swimming_pool","stadium","track"},
        "amenity": {"gym"},
    },
    "Dining": {
        "amenity": {"restaurant","cafe","bar","pub","fast_food","food_court","ice_cream"},
    },
    "Culture": {
        "amenity": {"theatre","cinema","library","arts_centre"},
        "tourism": {"museum","gallery","attraction"},
    },

    "Retail non-food": {
        "shop": {
            "clothes","shoes","electronics","mobile_phone","department_store",
            "hardware","furniture","books","gift","sports","florist","optician"
        }
    },
    "Public services": {
        "amenity": {"library"},  # se vuoi separarla da Culture (opzionale)
    },
    "Mobility services": {
        "amenity": {"bicycle_rental","car_rental","car_sharing","charging_station","fuel"},
    },
    "Accommodation": {
        "tourism": {"hotel","hostel","guest_house"},
    },
    "Entertainment": {
        "amenity": {"nightclub"},
        "leisure": {"water_park","theme_park"},
    },
    "Other services": {
    "craft": set(),   # oppure rimuovi proprio la key craft qui
    "shop": {"repair","travel_agency"},
    },
}

# Subset 15-min "essentials" (10) — quelle in TARGET_CATEGORIES
TARGET_ESSENTIAL_10 = [
    "Groceries",
    "Healthcare",
    "Education",
    "Civic services",
    "Daily services",
    "Transport",
    "Parks & green",
    "Sport & fitness",
    "Dining",
    "Culture"
]

# per sensitivity / appendix
TARGET_ESSENTIAL_PLUS_CHILDCARE = TARGET_ESSENTIAL_10 + ["Childcare"]

# Tutte le 16 categorie v1 — sensitivity analysis (supply già disponibile in cell_categories)
TARGET_ALL_16 = [
    "Groceries", "Healthcare", "Education", "Childcare",
    "Civic services", "Daily services", "Transport", "Parks & green",
    "Sport & fitness", "Dining", "Culture",
    "Retail non-food", "Mobility services", "Accommodation",
    "Entertainment", "Other services",
]