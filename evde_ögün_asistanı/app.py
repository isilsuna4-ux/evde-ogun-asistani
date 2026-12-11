from flask import Flask, render_template, request, redirect, url_for

app = Flask(__name__)

# Bağımsız proje durumu (kalori takip uygulamasından ayrı çalışır)
app_state = {
    "user": {
        "gender": "kadin",
        "age": 24,
        "height": 165.0,
        "weight": 60.0,
        "goal": "koru",  # "ver", "koru", "al"
    },
    "water_ml": 0,
    "meal_plan": None,
    "ingredients_text": "yumurta, domates, salatalık, peynir",
    "selected_meal": "kahvalti",
}

MEAL_RECIPES = [
    {
        "meal": "kahvalti",
        "title": "Peynirli Domatesli Omlet",
        "kcal": 330,
        "items": ["yumurta", "peynir", "domates", "zeytinyagi"],
        "recipe": "2 yumurtayı çırpıp az zeytinyağında pişir; üzerine peynir ve doğranmış domates ekle.",
    },
    {
        "meal": "kahvalti",
        "title": "Yulaflı Muzlu Kase",
        "kcal": 370,
        "items": ["yulaf", "sut", "muz", "tarcin"],
        "recipe": "Yulaf ve sütü kısık ateşte pişir; dilimlenmiş muz ve tarçınla servis et.",
    },
    {
        "meal": "ogle",
        "title": "Tavuklu Pirinç & Salata Tabağı",
        "kcal": 510,
        "items": ["tavuk", "pirinc", "salatalik", "marul", "limon"],
        "recipe": "Tavuğu pişir; haşlanmış pirinç ve limonlu salatalık-marul ile tabağını hazırla.",
    },
    {
        "meal": "ogle",
        "title": "Ton Balıklı Nohut Salatası",
        "kcal": 450,
        "items": ["ton baligi", "nohut", "domates", "salatalik", "zeytinyagi"],
        "recipe": "Haşlanmış nohut, domates, salatalık ve süzülmüş ton balığını zeytinyağı ile karıştır.",
    },
    {
        "meal": "aksam",
        "title": "Fırında Balık, Patates ve Brokoli",
        "kcal": 530,
        "items": ["balik", "patates", "brokoli", "zeytinyagi", "limon"],
        "recipe": "Doğranmış patates, brokoli ve balığı yağlı kağıtta az yağ ve limonla fırınla.",
    },
    {
        "meal": "aksam",
        "title": "Mercimek Çorbası & Kabak Sote",
        "kcal": 410,
        "items": ["mercimek", "kabak", "yogurt", "sogan"],
        "recipe": "Mercimek çorbasını pişir; yanında sotelenmiş kabak ve yoğurtla servis et.",
    },
]

MEAL_RATIOS = {
    "kahvalti": 0.25,
    "ogle": 0.35,
    "aksam": 0.30,
}


def compute_daily_kcal(user: dict) -> int:
    weight = float(user["weight"])
    height = float(user["height"])
    age = int(user["age"])
    gender = user["gender"]

    if gender == "erkek":
        bmr = 10 * weight + 6.25 * height - 5 * age + 5
    else:
        bmr = 10 * weight + 6.25 * height - 5 * age - 161

    tdee = bmr * 1.375
    goal = user.get("goal", "koru")

    if goal == "ver":
        target = tdee - 400
    elif goal == "al":
        target = tdee + 350
    else:
        target = tdee

    return max(1200, int(round(target)))


def normalize_tr(text: str) -> str:
    tr_map = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    return text.lower().translate(tr_map).strip()


def build_meal(meal: str, raw_ingredients: str, daily_kcal: int) -> dict:
    available = {
        normalize_tr(x)
        for x in raw_ingredients.split(",")
        if normalize_tr(x)
    }
    target_kcal = int(round(daily_kcal * MEAL_RATIOS.get(meal, 0.30)))

    pool = [r for r in MEAL_RECIPES if r["meal"] == meal] or MEAL_RECIPES
    ranked = []

    for r in pool:
        req = set(r["items"])
        matched = sorted(req.intersection(available))
        missing = sorted(req.difference(available))
        match_score = len(matched) / max(1, len(req))
        kcal_gap = abs(r["kcal"] - target_kcal)
        total_score = (match_score * 1000) - kcal_gap
        ranked.append((total_score, r, matched, missing))

    ranked.sort(key=lambda item: item[0], reverse=True)
    _, best, matched, missing = ranked[0]

    return {
        "title": best["title"],
        "kcal": best["kcal"],
        "target_kcal": target_kcal,
        "matched": matched,
        "missing": missing,
        "recipe": best["recipe"],
    }


@app.route("/")
def home():
    daily_kcal = compute_daily_kcal(app_state["user"])
    water_target = int(round(float(app_state["user"]["weight"]) * 35))
    return render_template(
        "index.html",
        user=app_state["user"],
        daily_kcal=daily_kcal,
        water_ml=app_state["water_ml"],
        water_target=water_target,
        meal_plan=app_state["meal_plan"],
        ingredients_text=app_state["ingredients_text"],
        selected_meal=app_state["selected_meal"],
    )


@app.route("/save-profile", methods=["POST"])
def save_profile():
    app_state["user"] = {
        "gender": request.form["gender"],
        "age": int(request.form["age"]),
        "height": float(request.form["height"]),
        "weight": float(request.form["weight"]),
        "goal": request.form["goal"],
    }
    return redirect(url_for("home"))


@app.route("/create-meal", methods=["POST"])
def create_meal():
    meal = request.form["meal"]
    ingredients = request.form.get("ingredients", "")
    app_state["selected_meal"] = meal
    app_state["ingredients_text"] = ingredients
    daily_kcal = compute_daily_kcal(app_state["user"])
    app_state["meal_plan"] = build_meal(meal, ingredients, daily_kcal)
    return redirect(url_for("home"))


@app.route("/water/add", methods=["POST"])
def water_add():
    amount = int(request.form.get("amount", 250))
    app_state["water_ml"] += max(0, amount)
    return redirect(url_for("home"))


@app.route("/water/reset", methods=["POST"])
def water_reset():
    app_state["water_ml"] = 0
    return redirect(url_for("home"))


if __name__ == "__main__":
    app.run(debug=True)