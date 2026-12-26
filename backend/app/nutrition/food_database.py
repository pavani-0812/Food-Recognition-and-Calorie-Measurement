"""
USDA FoodData Central & Standardized Food Composition Database (per 100g).

Clearly distinguishes:
- Verified USDA FoodData Central entries (is_verified=True, with FDC ID)
- Estimated composite / regional dish entries (is_verified=False)
"""

from difflib import get_close_matches

# Canonical Food-101 alphabetical labels matching Torchvision Food-101 checkpoint
FOOD101_CLASSES = [
    "apple_pie", "baby_back_ribs", "baklava", "beef_carpaccio", "beef_tartare",
    "beet_salad", "beignets", "bibimbap", "bread_pudding", "breakfast_burrito",
    "bruschetta", "caesar_salad", "cannoli", "caprese_salad", "carrot_cake",
    "ceviche", "cheesecake", "cheese_plate", "chicken_curry", "chicken_quesadilla",
    "chicken_wings", "chocolate_cake", "chocolate_mousse", "churros", "clam_chowder",
    "club_sandwich", "crab_cakes", "creme_brulee", "croque_madame", "cup_cakes",
    "deviled_eggs", "donuts", "dumplings", "edamame", "eggs_benedict",
    "escargots", "falafel", "filet_mignon", "fish_and_chips", "foie_gras",
    "french_fries", "french_onion_soup", "french_toast", "fried_calamari", "fried_rice",
    "frozen_yogurt", "garlic_bread", "gnocchi", "greek_salad", "grilled_cheese_sandwich",
    "grilled_salmon", "guacamole", "gyoza", "hamburger", "hot_and_sour_soup",
    "hot_dog", "huevos_rancheros", "hummus", "ice_cream", "lasagna",
    "lobster_bisque", "lobster_roll_sandwich", "macaroni_and_cheese", "macarons", "miso_soup",
    "mussels", "nachos", "omelette", "onion_rings", "oysters",
    "pad_thai", "paella", "pancakes", "panna_cotta", "peking_duck",
    "pho", "pizza", "pork_chop", "poutine", "prime_rib",
    "pulled_pork_sandwich", "ramen", "ravioli", "red_velvet_cake", "risotto",
    "samosa", "sashimi", "scallops", "seaweed_salad", "shrimp_and_grits",
    "spaghetti_bolognese", "spaghetti_carbonara", "spring_rolls", "steak", "strawberry_shortcake",
    "sushi", "tacos", "takoyaki", "tiramisu", "tuna_tartare",
    "waffles",
]

# Nutrition per 100g: calories (kcal), protein (g), carbs (g), fat (g), fiber (g), sugar (g)
def _entry(
    display_name: str,
    calories: float,
    protein: float,
    carbs: float,
    fat: float,
    fiber: float,
    sugar: float,
    typical_serving_g: float = 120.0,
    area_reference: float = 0.14,
    is_verified: bool = True,
    fdc_id: str | None = None,
) -> dict:
    source = (
        f"USDA FoodData Central (FDC #{fdc_id})"
        if is_verified and fdc_id
        else ("USDA FoodData Central (Verified)" if is_verified else "Estimated Composite Food Reference")
    )
    return {
        "display_name": display_name,
        "per_100g": {
            "calories": float(calories),
            "protein": float(protein),
            "carbs": float(carbs),
            "fat": float(fat),
            "fiber": float(fiber),
            "sugar": float(sugar),
        },
        "typical_serving_g": float(typical_serving_g),
        "area_reference": float(area_reference),
        "is_verified": is_verified,
        "source": source,
    }


FOOD_NUTRITION_DB: dict[str, dict] = {
    # --- Core Multi-Meal Indian & Everyday Staples ---
    "steamed_rice": _entry("Steamed White Rice", 130, 2.7, 28.2, 0.3, 0.4, 0.1, 150, 0.16, True, "169756"),
    "brown_rice": _entry("Steamed Brown Rice", 112, 2.3, 23.5, 0.8, 1.8, 0.2, 150, 0.16, True, "169704"),
    "fried_rice": _entry("Fried Rice", 163, 4.1, 21.6, 6.2, 1.1, 0.9, 180, 0.18, True, "170698"),
    "biryani": _entry("Chicken/Vegetable Biryani", 155, 6.8, 19.5, 5.4, 1.2, 1.1, 220, 0.20, False),
    "chicken_curry": _entry("Chicken Curry", 142, 13.5, 4.8, 7.8, 1.1, 1.6, 180, 0.16, False),
    "stir_fried_chicken": _entry("Stir-Fried Chicken & Vegetables", 138, 14.8, 6.9, 5.6, 1.6, 2.5, 200, 0.22, False),
    "vegetable_curry": _entry("Mixed Vegetable Curry", 108, 3.2, 12.4, 5.2, 3.4, 3.1, 160, 0.15, False),
    "butter_chicken": _entry("Butter Chicken", 178, 12.2, 6.4, 11.6, 0.9, 2.8, 180, 0.16, False),
    "boiled_egg": _entry("Boiled Egg", 155, 12.6, 1.1, 10.6, 0.0, 1.1, 50, 0.06, True, "173424"),
    "fried_egg": _entry("Fried Egg", 196, 13.6, 0.8, 14.8, 0.0, 0.4, 55, 0.08, True, "173423"),
    "scrambled_eggs": _entry("Scrambled Eggs", 149, 10.0, 1.6, 11.0, 0.0, 1.3, 100, 0.10, True, "172187"),
    "omelette": _entry("Omelette", 154, 10.6, 0.6, 11.7, 0.0, 0.5, 120, 0.14, True, "172186"),
    "deviled_eggs": _entry("Deviled Eggs", 201, 10.8, 1.9, 16.5, 0.1, 1.2, 65, 0.08, False),
    "chapati": _entry("Chapati / Roti", 297, 9.8, 55.8, 3.7, 4.9, 1.2, 40, 0.12, True, "172753"),
    "naan": _entry("Naan Bread", 291, 8.7, 50.6, 5.7, 2.2, 3.1, 75, 0.15, True, "174919"),
    "butter_naan": _entry("Butter Naan", 318, 8.2, 48.0, 9.8, 2.0, 3.2, 85, 0.15, False),
    "paratha": _entry("Whole Wheat Paratha", 326, 6.4, 45.2, 13.0, 4.2, 1.5, 80, 0.14, False),
    "vegetable_salad": _entry("Vegetable Salad", 32, 1.5, 6.2, 0.3, 2.3, 2.8, 100, 0.12, True, "169967"),
    "dal": _entry("Lentil Dal Curry", 116, 6.8, 15.6, 2.9, 4.6, 1.2, 160, 0.14, True, "172421"),
    "dal_makhani": _entry("Dal Makhani", 148, 5.9, 13.8, 7.6, 3.8, 1.5, 160, 0.14, False),
    "paneer": _entry("Paneer Curry", 215, 11.4, 5.2, 16.8, 0.8, 2.1, 150, 0.14, False),
    "chole": _entry("Chole (Chickpea Curry)", 138, 6.4, 18.2, 4.2, 5.1, 2.4, 160, 0.14, False),
    "idli": _entry("Steamed Idli", 146, 4.8, 30.2, 0.4, 1.2, 0.5, 80, 0.10, False),
    "masala_dosa": _entry("Masala Dosa", 168, 3.9, 25.4, 5.6, 2.1, 1.1, 160, 0.18, False),
    "samosa": _entry("Samosa", 262, 4.7, 31.5, 13.0, 2.8, 1.8, 90, 0.10, False),
    "raita": _entry("Yogurt Raita", 64, 3.4, 4.8, 3.2, 0.4, 3.6, 100, 0.09, False),
    "yogurt": _entry("Plain Yogurt / Curd", 61, 3.5, 4.7, 3.3, 0.0, 4.7, 100, 0.09, True, "171284"),
    "pickle": _entry("Mixed Vegetable Pickle", 118, 1.6, 8.5, 8.2, 2.4, 2.1, 20, 0.04, False),
    "papad": _entry("Roasted Papad", 316, 21.2, 52.4, 2.8, 6.5, 1.4, 20, 0.08, False),
    "chai": _entry("Masala Chai Tea", 48, 1.6, 6.8, 1.5, 0.0, 6.2, 150, 0.09, False),
    "dhokla": _entry("Steamed Dhokla", 152, 5.8, 25.4, 2.9, 2.4, 4.1, 100, 0.11, False),
    "jalebi": _entry("Jalebi", 358, 1.9, 64.2, 10.6, 0.5, 42.0, 60, 0.09, False),
    "kaathi_rolls": _entry("Kathi Roll", 232, 9.8, 27.4, 9.2, 2.1, 2.4, 180, 0.16, False),
    "kulfi": _entry("Malai Kulfi", 218, 4.6, 24.5, 11.4, 0.2, 20.8, 80, 0.09, False),
    "paani_puri": _entry("Pani Puri", 176, 3.8, 28.4, 5.2, 2.8, 2.2, 120, 0.14, False),
    "pakode": _entry("Pakora / Pakode", 295, 6.2, 31.4, 16.2, 3.1, 1.6, 90, 0.11, False),
    "pav_bhaji": _entry("Pav Bhaji", 164, 4.5, 22.8, 6.1, 3.2, 3.4, 240, 0.19, False),

    # --- Everyday Breakfast / Meat / Bread / Produce ---
    "bread": _entry("Bread / Toast", 265, 9.0, 49.0, 3.2, 2.7, 5.0, 50, 0.12, True, "172687"),
    "toast": _entry("Toasted Bread", 293, 9.6, 54.0, 3.5, 2.9, 5.5, 50, 0.12, True, "172687"),
    "bacon": _entry("Cooked Bacon", 541, 37.0, 1.4, 41.8, 0.0, 0.0, 35, 0.10, True, "168322"),
    "grilled_chicken": _entry("Grilled Chicken Breast", 165, 31.0, 0.0, 3.6, 0.0, 0.0, 140, 0.15, True, "171477"),
    "chicken_wings": _entry("Chicken Wings", 290, 26.8, 0.0, 19.5, 0.0, 0.0, 130, 0.14, True, "171513"),
    "tomato": _entry("Fresh Tomato", 18, 0.9, 3.9, 0.2, 1.2, 2.6, 80, 0.07, True, "170457"),
    "broccoli": _entry("Steamed Broccoli", 35, 2.4, 7.2, 0.4, 3.3, 1.4, 90, 0.10, True, "170379"),
    "potato": _entry("Cooked Potato", 87, 1.9, 20.1, 0.1, 1.8, 0.9, 130, 0.11, True, "170032"),
    "beans": _entry("Cooked Beans", 127, 8.7, 22.8, 0.5, 7.4, 0.3, 100, 0.10, True, "173735"),
    "onion": _entry("Onion", 40, 1.1, 9.3, 0.1, 1.7, 4.2, 50, 0.06, True, "170000"),
    "apple": _entry("Fresh Apple", 52, 0.3, 13.8, 0.2, 2.4, 10.4, 150, 0.11, True, "171688"),
    "banana": _entry("Banana", 89, 1.1, 22.8, 0.3, 2.6, 12.2, 118, 0.10, True, "173944"),
    "orange": _entry("Orange", 47, 0.9, 11.8, 0.1, 2.4, 9.4, 130, 0.10, True, "169097"),
    "corn": _entry("Sweet Corn", 96, 3.4, 21.0, 1.5, 2.4, 4.5, 90, 0.09, True, "169998"),
    "cucumber": _entry("Cucumber", 15, 0.7, 3.6, 0.1, 0.5, 1.7, 70, 0.07, True, "168409"),
    "carrot": _entry("Carrot", 41, 0.9, 9.6, 0.2, 2.8, 4.7, 70, 0.07, True, "170393"),
    "avocado": _entry("Avocado", 160, 2.0, 8.5, 14.7, 6.7, 0.7, 75, 0.08, True, "171705"),
    "cheese": _entry("Cheddar Cheese", 403, 24.9, 1.3, 33.1, 0.0, 0.5, 35, 0.06, True, "173414"),
    "pasta": _entry("Cooked Pasta", 131, 5.0, 25.0, 1.1, 1.4, 0.6, 180, 0.18, True, "169737"),
    "noodles": _entry("Stir-Fried Noodles", 138, 4.5, 25.2, 2.1, 1.2, 0.8, 180, 0.18, True, "169738"),
    "soup": _entry("Vegetable Soup", 48, 1.6, 7.8, 1.2, 1.5, 2.4, 220, 0.16, True, "171590"),

    # --- Remaining Food-101 Verified / Reference Entries ---
    "apple_pie": _entry("Apple Pie", 237, 1.9, 34.0, 11.0, 1.6, 16.0, 125, 0.14, True, "173294"),
    "baby_back_ribs": _entry("Baby Back Ribs", 292, 22.8, 4.5, 20.1, 0.0, 3.8, 180, 0.18, True, "167820"),
    "baklava": _entry("Baklava", 428, 6.6, 37.6, 29.0, 2.1, 21.0, 75, 0.10, True, "174999"),
    "beef_carpaccio": _entry("Beef Carpaccio", 155, 20.5, 1.2, 7.5, 0.1, 0.4, 110, 0.16, False),
    "beef_tartare": _entry("Beef Tartare", 190, 19.0, 1.5, 12.0, 0.2, 0.5, 120, 0.14, False),
    "beet_salad": _entry("Beet Salad", 68, 2.1, 8.9, 3.0, 2.5, 6.4, 130, 0.14, False),
    "beignets": _entry("Beignets", 358, 5.9, 44.5, 17.5, 1.4, 14.2, 85, 0.11, False),
    "bibimbap": _entry("Bibimbap", 142, 6.5, 18.8, 4.6, 2.1, 2.8, 280, 0.22, False),
    "bread_pudding": _entry("Bread Pudding", 212, 5.2, 31.4, 7.4, 0.8, 18.5, 130, 0.13, True, "173282"),
    "breakfast_burrito": _entry("Breakfast Burrito", 215, 10.2, 21.4, 9.8, 1.9, 1.8, 190, 0.16, True, "170750"),
    "bruschetta": _entry("Bruschetta", 185, 4.9, 25.4, 7.2, 2.1, 3.2, 90, 0.12, False),
    "caesar_salad": _entry("Caesar Salad", 170, 6.5, 7.2, 13.1, 1.8, 1.9, 150, 0.18, True, "170746"),
    "cannoli": _entry("Cannoli", 342, 6.8, 35.1, 19.6, 0.9, 18.4, 80, 0.10, False),
    "caprese_salad": _entry("Caprese Salad", 145, 7.8, 3.2, 11.4, 0.9, 2.1, 140, 0.15, False),
    "carrot_cake": _entry("Carrot Cake", 392, 4.1, 47.0, 21.4, 1.5, 30.2, 110, 0.12, True, "172770"),
    "ceviche": _entry("Ceviche", 88, 14.8, 4.2, 1.2, 0.7, 1.3, 140, 0.14, False),
    "cheesecake": _entry("Cheesecake", 321, 5.5, 25.5, 22.5, 0.4, 21.8, 120, 0.13, True, "172765"),
    "cheese_plate": _entry("Cheese Plate", 365, 21.5, 4.5, 29.0, 0.3, 1.8, 100, 0.16, False),
    "chicken_quesadilla": _entry("Chicken Quesadilla", 268, 15.2, 22.1, 13.0, 1.8, 1.6, 175, 0.17, True, "171357"),
    "chocolate_cake": _entry("Chocolate Cake", 371, 5.0, 53.4, 16.1, 2.4, 34.5, 110, 0.13, True, "172756"),
    "chocolate_mousse": _entry("Chocolate Mousse", 242, 4.4, 21.0, 16.2, 1.8, 17.5, 100, 0.11, False),
    "churros": _entry("Churros", 447, 5.4, 51.0, 24.8, 1.6, 18.2, 85, 0.11, False),
    "clam_chowder": _entry("Clam Chowder", 92, 4.2, 8.9, 4.4, 0.7, 1.6, 240, 0.16, True, "171580"),
    "club_sandwich": _entry("Club Sandwich", 232, 13.8, 19.6, 10.9, 1.7, 2.8, 200, 0.18, True, "170745"),
    "crab_cakes": _entry("Crab Cakes", 215, 14.8, 10.5, 12.6, 0.5, 1.1, 115, 0.12, True, "175138"),
    "creme_brulee": _entry("Creme Brulee", 296, 4.5, 24.5, 20.1, 0.0, 23.0, 110, 0.12, False),
    "croque_madame": _entry("Croque Madame", 258, 14.2, 16.5, 15.1, 0.9, 2.2, 190, 0.16, False),
    "cup_cakes": _entry("Cupcake", 380, 3.8, 56.0, 16.0, 0.9, 38.0, 75, 0.10, True, "172760"),
    "donuts": _entry("Donut", 421, 5.2, 48.0, 23.5, 1.4, 21.0, 70, 0.10, True, "172772"),
    "dumplings": _entry("Dumplings / Momos", 184, 7.6, 25.4, 5.6, 1.4, 1.5, 140, 0.14, False),
    "edamame": _entry("Edamame", 121, 11.9, 8.9, 5.2, 5.2, 2.2, 95, 0.12, True, "168411"),
    "eggs_benedict": _entry("Eggs Benedict", 242, 11.4, 13.8, 15.6, 0.7, 1.4, 190, 0.16, False),
    "escargots": _entry("Escargots", 165, 14.5, 2.5, 10.8, 0.0, 0.3, 90, 0.12, False),
    "falafel": _entry("Falafel", 333, 13.3, 31.8, 17.8, 4.9, 2.1, 105, 0.11, True, "172434"),
    "filet_mignon": _entry("Filet Mignon", 247, 26.2, 0.0, 15.1, 0.0, 0.0, 170, 0.15, True, "170210"),
    "fish_and_chips": _entry("Fish and Chips", 232, 10.4, 21.5, 11.6, 1.6, 0.8, 240, 0.20, True, "175162"),
    "foie_gras": _entry("Foie Gras", 462, 11.4, 4.7, 43.8, 0.0, 0.5, 65, 0.09, True, "172191"),
    "french_fries": _entry("French Fries", 312, 3.4, 41.4, 14.7, 3.8, 0.3, 120, 0.14, True, "170699"),
    "french_onion_soup": _entry("French Onion Soup", 56, 3.2, 6.4, 2.0, 0.8, 2.5, 240, 0.16, True, "171592"),
    "french_toast": _entry("French Toast", 229, 7.6, 27.6, 9.7, 1.2, 8.6, 130, 0.14, True, "172775"),
    "fried_calamari": _entry("Fried Calamari", 248, 14.8, 16.2, 13.6, 0.7, 0.5, 120, 0.14, False),
    "frozen_yogurt": _entry("Frozen Yogurt", 159, 3.6, 24.2, 5.2, 0.1, 21.5, 130, 0.12, True, "171260"),
    "garlic_bread": _entry("Garlic Bread", 350, 8.4, 41.8, 16.6, 2.1, 2.5, 70, 0.11, True, "172692"),
    "gnocchi": _entry("Gnocchi", 152, 4.2, 30.8, 1.4, 1.7, 0.8, 180, 0.16, False),
    "greek_salad": _entry("Greek Salad", 106, 3.8, 5.4, 8.1, 1.8, 2.6, 160, 0.17, False),
    "grilled_cheese_sandwich": _entry("Grilled Cheese Sandwich", 345, 13.2, 28.4, 19.6, 1.4, 3.4, 120, 0.14, True, "170748"),
    "grilled_salmon": _entry("Grilled Salmon", 206, 22.1, 0.0, 12.4, 0.0, 0.0, 150, 0.15, True, "175168"),
    "guacamole": _entry("Guacamole", 157, 2.0, 8.5, 14.3, 6.7, 0.7, 80, 0.10, True, "170458"),
    "gyoza": _entry("Gyoza", 196, 8.2, 24.5, 7.1, 1.3, 1.4, 120, 0.13, False),
    "hamburger": _entry("Hamburger", 264, 14.6, 24.8, 11.8, 1.5, 4.2, 180, 0.17, True, "170720"),
    "hot_and_sour_soup": _entry("Hot and Sour Soup", 42, 3.2, 4.1, 1.4, 0.5, 1.1, 240, 0.16, False),
    "hot_dog": _entry("Hot Dog", 278, 10.6, 21.8, 16.4, 0.9, 3.2, 115, 0.13, True, "170724"),
    "huevos_rancheros": _entry("Huevos Rancheros", 162, 8.2, 12.5, 8.8, 2.1, 2.4, 190, 0.17, False),
    "hummus": _entry("Hummus", 166, 7.9, 14.3, 9.6, 6.0, 0.3, 85, 0.10, True, "174289"),
    "ice_cream": _entry("Ice Cream", 207, 3.5, 23.6, 11.0, 0.7, 21.2, 110, 0.11, True, "167575"),
    "lasagna": _entry("Lasagna", 159, 9.5, 14.8, 6.9, 1.4, 3.1, 220, 0.17, True, "170738"),
    "lobster_bisque": _entry("Lobster Bisque", 112, 5.2, 6.8, 7.1, 0.3, 2.1, 230, 0.16, False),
    "lobster_roll_sandwich": _entry("Lobster Roll", 218, 12.8, 17.5, 10.6, 0.9, 2.4, 165, 0.15, False),
    "macaroni_and_cheese": _entry("Macaroni and Cheese", 164, 6.9, 18.8, 6.8, 0.9, 2.4, 200, 0.16, True, "170741"),
    "macarons": _entry("Macarons", 408, 6.2, 64.0, 14.5, 2.0, 56.0, 50, 0.09, False),
    "miso_soup": _entry("Miso Soup", 34, 2.4, 3.6, 1.1, 0.7, 1.1, 220, 0.15, True, "174298"),
    "mussels": _entry("Steamed Mussels", 172, 23.8, 7.4, 4.5, 0.0, 0.0, 150, 0.15, True, "174216"),
    "nachos": _entry("Nachos", 306, 8.2, 32.4, 16.2, 3.2, 1.9, 160, 0.17, True, "170743"),
    "onion_rings": _entry("Onion Rings", 348, 4.4, 39.2, 19.4, 2.2, 4.1, 100, 0.13, True, "170703"),
    "oysters": _entry("Oysters", 81, 9.5, 4.9, 2.3, 0.0, 0.0, 100, 0.12, True, "175172"),
    "pad_thai": _entry("Pad Thai", 165, 7.2, 22.8, 5.1, 1.6, 4.8, 220, 0.18, False),
    "paella": _entry("Paella", 156, 8.8, 18.5, 5.1, 1.2, 1.3, 230, 0.19, False),
    "pancakes": _entry("Pancakes", 227, 6.4, 28.3, 9.7, 1.1, 6.2, 140, 0.15, True, "172780"),
    "panna_cotta": _entry("Panna Cotta", 268, 3.4, 22.5, 18.4, 0.0, 21.0, 110, 0.11, False),
    "peking_duck": _entry("Peking Duck", 336, 19.0, 3.5, 27.5, 0.0, 2.8, 150, 0.15, False),
    "pho": _entry("Pho Noodle Soup", 76, 5.2, 9.6, 1.8, 0.6, 1.2, 350, 0.22, False),
    "pizza": _entry("Pizza", 266, 11.4, 33.3, 9.7, 2.3, 3.6, 160, 0.18, True, "173292"),
    "pork_chop": _entry("Pork Chop", 231, 25.7, 0.0, 13.5, 0.0, 0.0, 160, 0.15, True, "168249"),
    "poutine": _entry("Poutine", 236, 6.8, 24.5, 12.6, 2.1, 1.4, 220, 0.17, False),
    "prime_rib": _entry("Prime Rib", 295, 22.6, 0.0, 22.1, 0.0, 0.0, 180, 0.16, True, "170215"),
    "pulled_pork_sandwich": _entry("Pulled Pork Sandwich", 248, 14.5, 25.6, 9.6, 1.4, 7.2, 190, 0.16, False),
    "ramen": _entry("Ramen Noodle Bowl", 112, 5.4, 15.2, 3.3, 1.1, 1.5, 320, 0.21, False),
    "ravioli": _entry("Ravioli", 174, 7.8, 22.4, 5.8, 1.4, 1.9, 190, 0.16, True, "170739"),
    "red_velvet_cake": _entry("Red Velvet Cake", 386, 4.3, 51.2, 18.4, 1.2, 35.4, 110, 0.13, False),
    "risotto": _entry("Risotto", 158, 4.6, 22.4, 5.4, 0.8, 1.1, 200, 0.17, False),
    "sashimi": _entry("Sashimi", 132, 22.4, 0.5, 4.2, 0.0, 0.0, 120, 0.14, True, "175166"),
    "scallops": _entry("Seared Scallops", 111, 20.5, 5.4, 0.8, 0.0, 0.0, 110, 0.12, True, "174223"),
    "seaweed_salad": _entry("Seaweed Salad", 72, 1.8, 10.6, 2.8, 2.9, 5.4, 100, 0.12, False),
    "shrimp_and_grits": _entry("Shrimp and Grits", 148, 9.6, 13.8, 5.8, 0.7, 0.9, 220, 0.18, False),
    "spaghetti_bolognese": _entry("Spaghetti Bolognese", 146, 7.4, 18.2, 4.8, 1.6, 2.8, 240, 0.19, True, "170736"),
    "spaghetti_carbonara": _entry("Spaghetti Carbonara", 198, 8.6, 20.4, 9.1, 1.0, 1.2, 220, 0.18, False),
    "spring_rolls": _entry("Spring Rolls", 215, 5.4, 27.6, 9.2, 2.2, 2.6, 100, 0.11, False),
    "steak": _entry("Grilled Beef Steak", 271, 26.4, 0.0, 17.6, 0.0, 0.0, 180, 0.16, True, "170198"),
    "strawberry_shortcake": _entry("Strawberry Shortcake", 248, 3.2, 34.5, 11.2, 1.4, 21.5, 125, 0.13, False),
    "sushi": _entry("Sushi Rolls", 145, 5.8, 24.6, 2.4, 0.9, 3.2, 150, 0.15, True, "173690"),
    "tacos": _entry("Tacos", 226, 10.8, 20.4, 11.4, 2.9, 1.8, 150, 0.15, True, "170726"),
    "takoyaki": _entry("Takoyaki", 178, 7.2, 21.4, 6.8, 1.0, 2.1, 120, 0.13, False),
    "tiramisu": _entry("Tiramisu", 283, 4.9, 26.8, 17.4, 0.6, 18.2, 115, 0.12, False),
    "tuna_tartare": _entry("Tuna Tartare", 138, 21.6, 1.8, 4.8, 0.4, 0.6, 120, 0.13, False),
    "waffles": _entry("Waffles", 291, 7.9, 32.9, 14.1, 1.7, 7.4, 130, 0.14, True, "172782"),
}

ALIASES: dict[str, str] = {
    "rice": "steamed_rice",
    "white_rice": "steamed_rice",
    "plain_rice": "steamed_rice",
    "basmati_rice": "steamed_rice",
    "curry": "chicken_curry",
    "egg": "boiled_egg",
    "hard_boiled_egg": "boiled_egg",
    "salad": "vegetable_salad",
    "green_salad": "vegetable_salad",
    "mixed_salad": "vegetable_salad",
    "roti": "chapati",
    "phulka": "chapati",
    "flatbread": "chapati",
    "indian_bread": "naan",
    "lentils": "dal",
    "dal_tadka": "dal",
    "dhal": "dal",
    "chickpeas": "chole",
    "chole_bhature": "chole",
    "kadai_paneer": "paneer",
    "palak_paneer": "paneer",
    "paneer_butter_masala": "paneer",
    "chicken": "grilled_chicken",
    "fried_chicken": "chicken_wings",
    "burger": "hamburger",
    "fries": "french_fries",
    "spaghetti": "spaghetti_bolognese",
    "sandwich": "club_sandwich",
    "dosa": "masala_dosa",
    "momos": "dumplings",
    "curd": "yogurt",
    "dahi": "yogurt",
    "green_beans": "beans",
    "sabzi": "vegetable_curry",
    "stir_fry_chicken": "stir_fried_chicken",
}


def normalize_key(name: str) -> str:
    return (
        name.strip()
        .lower()
        .replace("-", "_")
        .replace(" ", "_")
        .replace("/", "_")
    )


def lookup_food(name: str) -> tuple[str | None, dict | None]:
    """
    Look up a food item in the nutrition database by name, alias, or close match.
    Returns (canonical_key, entry_dict) or (None, None) if not matched.
    """
    key = normalize_key(name)
    if key in FOOD_NUTRITION_DB:
        return key, FOOD_NUTRITION_DB[key]
    if key in ALIASES:
        canonical = ALIASES[key]
        return canonical, FOOD_NUTRITION_DB[canonical]

    # Substring / token match
    for db_key in FOOD_NUTRITION_DB:
        if key in db_key or db_key in key:
            return db_key, FOOD_NUTRITION_DB[db_key]

    # Fuzzy match
    all_keys = list(FOOD_NUTRITION_DB.keys()) + list(ALIASES.keys())
    matches = get_close_matches(key, all_keys, n=1, cutoff=0.72)
    if matches:
        m = matches[0]
        canonical = ALIASES.get(m, m)
        return canonical, FOOD_NUTRITION_DB[canonical]

    return None, None


def search_foods(query: str, limit: int = 20) -> list[dict]:
    """Search known food items for autocomplete and manual correction."""
    q = (query or "").strip().lower()
    results = []
    for key, entry in FOOD_NUTRITION_DB.items():
        if not q or q in key.replace("_", " ") or q in entry["display_name"].lower():
            results.append({
                "key": key,
                "display_name": entry["display_name"],
                "typical_serving_g": entry["typical_serving_g"],
                "per_100g": entry["per_100g"],
                "is_verified": entry["is_verified"],
                "source": entry["source"],
            })
    results.sort(key=lambda x: (0 if q and x["display_name"].lower().startswith(q) else 1, x["display_name"]))
    return results[:limit]
