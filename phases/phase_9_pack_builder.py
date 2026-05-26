import csv
import sys
import re
from pathlib import Path
import unicodedata
from collections import defaultdict
import itertools
import uuid

def norm(s):
    s = str(s or "")
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", s.lower())

def detect_delimiter(text):
    for d in ("\t", ";", ","):
        if text.count(d) > 10:
            return d
    return ","

PACK_IMAGES = {
    "anime": [
        "https://www.kume-newen.com/wp-content/uploads/pack-anime-cinematico-coleccionistas-kume-newen.webp",
        "https://www.kume-newen.com/wp-content/uploads/pack-anime-clasico-nostalgico-kume-newen.png",
    ],
    "cine": [
        "https://www.kume-newen.com/wp-content/uploads/pack-cine-premium-coleccionistas-kume-newen.png",
        "https://www.kume-newen.com/wp-content/uploads/pack-peliculas-blockbuster-kume-newen.webp",
        "https://www.kume-newen.com/wp-content/uploads/pack-peliculas-coleccionistas-premium-kume-newen.webp",
    ],
    "series": [
        "https://www.kume-newen.com/wp-content/uploads/pack-series-cine-universo-coleccionista-kume-newen.webp",
        "https://www.kume-newen.com/wp-content/uploads/pack-series-sci-fi-fantasia-kume-newen.png",
    ],
    "musica": [
        "https://www.kume-newen.com/wp-content/uploads/pack-musica-pop-coleccionistas-kume-newen.png",
        "https://www.kume-newen.com/wp-content/uploads/pack-musica-rock-legendario-kume-newen.webp",
        "https://www.kume-newen.com/wp-content/uploads/pack-musica-universo-artistas-kume-newen.webp",
    ],
    "videojuegos": [
        "https://www.kume-newen.com/wp-content/uploads/pack-videojuegos-futurista-nextgen-kume-newen.png",
        "https://www.kume-newen.com/wp-content/uploads/pack-videojuegos-retro-vintage-kume-newen.webp",
        "https://www.kume-newen.com/wp-content/uploads/pack-videojuegos-universo-gamer-kume-newen.webp",
    ],
    "deportes": [
        "https://www.kume-newen.com/wp-content/uploads/pack-deportes-coleccionistas-legendarios-kume-newen.png",
    ],
}

IMAGE_ROTATORS = {k: itertools.cycle(v) for k, v in PACK_IMAGES.items()}

CATEGORY_ALIAS = {
    "peliculas": "cine",
    "disney": "cine",
}

def main():
    if len(sys.argv) < 3:
        print("ERROR: uso -> input.csv output.csv")
        sys.exit(1)

    input_csv = Path(sys.argv[1]).resolve()
    output_csv = Path(sys.argv[2]).resolve()

    raw = input_csv.read_text(encoding="utf-8-sig", errors="ignore")
    delimiter = detect_delimiter(raw)

    reader = csv.DictReader(raw.splitlines(), delimiter=delimiter)
    headers = reader.fieldnames or []

    # 🔴 ÚNICO CAMBIO: MAPEO
    col_type = "Type" if "Type" in headers else "Tipo"
    col_sku  = "SKU"
    col_name = "Name" if "Name" in headers else "Nombre"
    col_reg  = "Regular price" if "Regular price" in headers else "Precio normal"
    col_sale = "Sale price" if "Sale price" in headers else "Precio rebaja"
    col_cat  = "Categories" if "Categories" in headers else "Categorías"
    col_img  = "Images" if "Images" in headers else "Imágenes"
    col_tags = "Tags" if "Tags" in headers else "Etiquetas"
    col_meta = "Meta: woosb_products"

    for c in (col_type, col_sku, col_name, col_reg, col_cat, col_img, col_tags):
        if c not in headers:
            print(f"ERROR: falta columna {c}")
            sys.exit(1)

    if col_sale not in headers:
        headers.append(col_sale)
    if col_meta not in headers:
        headers.append(col_meta)

    rows = list(reader)

    by_cat = defaultdict(list)
    for r in rows:
        if "simple" not in str(r.get(col_type, "")).lower():
            continue

        raw_cat = str(r.get(col_cat, "")).strip()
        name_norm = norm(r.get(col_name, ""))

        parent_cat = raw_cat.split(">")[0].strip() if raw_cat else ""

        # 🔥 FORZAR categoría SIEMPRE basada en nombre
        if "pokemon" in name_norm:
            parent_cat = "Pokemon"

        elif "naruto" in name_norm or "dragonball" in name_norm or "onepiece" in name_norm:
            parent_cat = str(r.get(col_name, "")).split(" ")[0]

        elif "marvel" in name_norm or "dc" in name_norm or "batman" in name_norm or "spiderman" in name_norm:
            parent_cat = "Cine"

        elif "funko" in name_norm or "pop" in name_norm:
            parent_cat = "Funko Pop"

        elif "figura" in name_norm or "figure" in name_norm:
            parent_cat = "Figuras"

        # 🔥 SOLO si no detecta nada
        elif not parent_cat or "sincategorizar" in norm(parent_cat) or "uncategorized" in norm(parent_cat):
            parent_cat = "Anime"   # fallback con imagen SIEMPRE

        # 🔥 si ya venía bien, lo respetas
        by_cat[parent_cat].append(r)

    def price(v):
        try:
            return float(str(v).replace(",", "."))
        except:
            return 0.0

    pack_rows = []

    for cat, items in by_cat.items():
        raw_key = norm(cat)
        cat_key = CATEGORY_ALIAS.get(raw_key, raw_key)

        if cat_key not in PACK_IMAGES:
            cat_key = "cine"

        subgroups = defaultdict(list)

        for r in items:
            name_norm = norm(r[col_name])
            cat_norm = norm(r[col_cat])

            tags_raw = str(r.get(col_tags, ""))
            tags = [t.strip() for t in tags_raw.split(",") if t.strip()]

            stopwords = {"figura", "funko", "producto", "llavero", "pop"}

            clean_tags = [t for t in tags if t.strip()]

            if not clean_tags:
                clean_tags = [norm(r.get(col_cat, ""))]

            # coger la etiqueta más larga (más específica)
            valid_tags = clean_tags

            if valid_tags:
                key = norm(valid_tags[0])
            else:
                key = norm(max(clean_tags, key=len))

            subgroups[key].append(r)


        used_skus = set()

        for group_items in subgroups.values():

            clean_items = []
            for r in group_items:
                sku = r[col_sku]
                if sku not in used_skus:
                    clean_items.append(r)

            if len(clean_items) < 2:
                continue

            # packs de 2 o 3
            i = 0
            while i < len(clean_items) - 1:

                group = clean_items[i:i+3]

                if len(group) < 2:
                    break

                skus = []
                for g in group:
                    if g[col_sku] not in skus:
                        skus.append(g[col_sku])

                if len(skus) < 2:
                    i += 3
                    continue

                names = []
                used_names = set()

                for g in group:
                    tags_raw = str(g.get(col_tags, ""))
                    tags = [t.strip() for t in tags_raw.split(",") if t.strip()]

                    stopwords = {"figura", "funko", "producto", "llavero", "pop"}

                    clean_tags = [
                        t for t in tags
                        if len(t) > 3
                        and not any(s in t.lower() for s in stopwords)
                        and "sin categorizar" not in t.lower()
                        and "uncategorized" not in t.lower()
                    ]

                    if not clean_tags:
                        clean_tags = tags

                    # 🔥 coger la mejor etiqueta que NO esté repetida
                    name = None
                    for t in sorted(clean_tags, key=len, reverse=True):
                        if t not in used_names:
                            name = t
                            break

                    if not name:
                        name = clean_tags[0] if clean_tags else "item"

                    used_names.add(name)
                    names.append(name)

                regular_price = round(sum(price(g[col_reg]) for g in group), 2)
                sale_price = round(regular_price * 0.9, 2)

                pack_sku = f"PACK-{cat_key.upper()}-{uuid.uuid4().hex[:8]}"
                img = next(IMAGE_ROTATORS[cat_key]) if cat_key in IMAGE_ROTATORS else ""

                pack = {h: "" for h in headers}
                pack[col_type] = "woosb"
                pack[col_sku] = pack_sku
                if len(names) < 2:
                    continue

                pack[col_name] = "Pack " + " + ".join(names[:2])
                pack[col_reg] = str(regular_price).replace(".", ",")
                pack[col_sale] = str(sale_price).replace(".", ",")
                pack[col_cat] = cat
                pack[col_img] = img
                pack[col_meta] = ",".join(skus)

                pack_rows.append(pack)

                for sku in skus:
                    used_skus.add(sku)

                i += 3

    if not pack_rows:
        print("ERROR: no se generó ningún pack")
        sys.exit(1)

    with output_csv.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=headers, delimiter=delimiter)
        writer.writeheader()
        writer.writerows(pack_rows)

    print("OK — packs generados:", output_csv)

if __name__ == "__main__":
    main()