import sys
import shutil
import csv
from pathlib import Path
import yaml
import unicodedata
import re

def normalize(text):
    text = text.lower()
    text = unicodedata.normalize("NFD", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return text

def clean_text(text):
    text = text.replace("_", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()

def load_yaml(path):
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def detectar_categoria(nombre, rules):
    n = normalize(nombre)

    for bloque, data in rules.items():
        if not isinstance(data, dict):
            continue
        if "franchises" not in data:
            continue

        for fdata in data["franchises"].values():
            for kw in fdata.get("keywords", []):
                if normalize(kw) in n:
                    return " > ".join(fdata.get("category_path", []))

    return "Sin categorizar"

def detectar_marca(nombre, brand_rules):
    n = normalize(nombre)

    for marca, kws in brand_rules.get("brands", {}).items():
        for kw in kws:
            if normalize(kw) in n:
                return marca

    return ""

def generar_etiquetas(nombre, marca, categoria):

    etiquetas = []

    etiquetas.append("figura")
    etiquetas.append("coleccionismo")

    if marca:
        etiquetas.append(marca)

    franquicia = ""

    if ">" in categoria:
        franquicia = categoria.split(">")[-1].strip()

    if franquicia:
        etiquetas.append(franquicia)

    nombre_limpio = clean_text(nombre)

    palabras = nombre_limpio.split()

    personaje_tokens = []

    for p in palabras:

        np = normalize(p)

        if np in {
            "figura",
            "funko",
            "pop",
            "mega",
            "vinyl",
            "super",
            "sized",
            "rides",
            "deluxe",
            "edition",
            "exclusive"
        }:
            continue

        personaje_tokens.append(p)

    personaje = " ".join(personaje_tokens[:3]).strip()

    if personaje:
        etiquetas.append(personaje)

    final = []

    for e in etiquetas:

        e = clean_text(e)

        if e and e.lower() not in [x.lower() for x in final]:
            final.append(e)

    return ", ".join(final)
def limpiar_tokens(texto):
    texto = re.sub(r"\b(figura)\s+\1\b", r"\1", texto, flags=re.IGNORECASE)
    texto = re.sub(r"\b(minix)\s+\1\b", r"\1", texto, flags=re.IGNORECASE)
    texto = re.sub(r"\s+", " ", texto)
    return texto.strip()

def detectar_elementos(nombre, categoria, marca):
    base = clean_text(nombre)

    franquicia = ""
    if ">" in categoria:
        franquicia = categoria.split(">")[-1].strip()

    if not franquicia or franquicia.lower() == "sin categorizar":
        franquicia = ""

    palabras = base.split()

    stopwords_nombre = {
        "figura", "producto", "pop", "funko", "star", "wars",
        "marvel", "disney", "anime", "manga", "cm", "the"
    }

    personaje_tokens_tmp = [
        p for p in palabras
        if normalize(p) not in stopwords_nombre
        and not re.match(r"^\d+$", p)
    ]

    personaje = " ".join(personaje_tokens_tmp[:3]).strip()

    tipo = ""
    if "figura" in normalize(base):
        tipo = "Figura"
    elif "camiseta" in normalize(base):
        tipo = "Camiseta"
    elif "taza" in normalize(base):
        tipo = "Taza"
    else:
        tipo = "Producto"

    return base, personaje, franquicia, marca, tipo

def main():
    base_path = Path.cwd()
    script_dir = Path(__file__).resolve().parent

    input_csv = base_path / sys.argv[1]
    output_csv = base_path / sys.argv[2]

    rules = load_yaml(script_dir / "rules_categories.yml")
    brand_rules = load_yaml(script_dir / "brand_rules.yml")

    # COPIA EXACTA
    shutil.copyfile(input_csv, output_csv)

    # LEER
    with open(output_csv, "r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f, delimiter=";"))

    # MODIFICAR SOLO NOMBRE Y DESCRIPCIÓN
    for i in range(1, len(rows)):

        row = rows[i]

        # 🔥 saltar filas vacías
        if not row or all(not str(c).strip() for c in row):
            continue

        # 🔥 saltar filas sin nombre (producto real)
        if len(row) < 5 or not row[4].strip():
            continue

        if len(row) < 29:
            continue

        nombre_original = row[4]

        categoria = detectar_categoria(nombre_original, rules)
        marca = detectar_marca(nombre_original, brand_rules)

        base_nombre, personaje, franquicia, marca_txt, tipo = detectar_elementos(nombre_original, categoria, marca)

        variante = i % 8

        # 🔥 NOMBRES ORDENADOS (SOLO REORDENAR LO YA EXISTENTE)
        base = clean_text(nombre_original)

        extra_match = re.search(r"\b\d+\s?cm\b", base.lower())
        extra = extra_match.group(0) if extra_match else ""

        base_sin_extra = re.sub(r"\b\d+\s?cm\b", "", base, flags=re.IGNORECASE).strip()

        tokens = base_sin_extra.split()
        vistos = []
        for t in tokens:
            if t.lower() not in [v.lower() for v in vistos]:
                vistos.append(t)

        tokens = vistos

        tipo_token = ""
        resto = []

        if tokens:
            if tokens[0].lower() in ["figura", "camiseta", "taza", "producto"]:
                tipo_token = tokens[0]
                resto = tokens[1:]
            else:
                tipo_token = tipo if tipo else ""
                resto = tokens

        franquicia_tokens = franquicia.split() if franquicia else []

        personaje_tokens = resto[:]
        if franquicia_tokens:
            resto_norm = [normalize(x) for x in resto]
            fran_norm = [normalize(x) for x in franquicia_tokens]

            if len(resto_norm) >= len(fran_norm):
                for idx in range(len(resto_norm) - len(fran_norm) + 1):
                    if resto_norm[idx:idx + len(fran_norm)] == fran_norm:
                        personaje_tokens = resto[:idx] + resto[idx + len(franquicia_tokens):]
                        break

        personaje_txt = " ".join(personaje_tokens).strip()

        partes_nombre = []

        if tipo_token:
            partes_nombre.append(tipo_token)

        if marca and normalize(marca) not in normalize(" ".join(partes_nombre)):
            partes_nombre.append(marca)

        if personaje_txt:
            partes_nombre.append(personaje_txt)

        if franquicia:
            partes_nombre.append(franquicia)

        if extra:
            partes_nombre.append(extra)

        nuevo_nombre = " ".join(partes_nombre).strip()
        nuevo_nombre = re.sub(r"\s+", " ", nuevo_nombre)

        if not nuevo_nombre:
            nuevo_nombre = base_nombre

        # 🔥 DESCRIPCIONES PRO (LARGAS Y SIN FALLOS)
        if variante == 0:
            descripcion = f"{nuevo_nombre}. Figura coleccionable de {personaje_txt or personaje or franquicia or 'cultura pop'}, vinculada al universo {franquicia or 'coleccionista'}. Una pieza pensada para fans que buscan ampliar su colección con un producto reconocible, fácil de exponer y coherente con otros artículos de la misma línea."

        elif variante == 1:
            descripcion = f"{nuevo_nombre}. Producto orientado a coleccionistas de {franquicia or 'figuras y merchandising'}, ideal para quienes buscan una pieza temática con presencia visual clara. Encaja bien en vitrinas, estanterías y composiciones junto a otros personajes relacionados."

        elif variante == 2:
            descripcion = f"{nuevo_nombre}. Figura pensada para fans de {personaje_txt or franquicia or 'la cultura pop'} que quieren reforzar su colección con una pieza específica y reconocible. Su formato permite integrarla fácilmente dentro de colecciones de cine, series, anime, videojuegos o cultura pop."

        elif variante == 3:
            descripcion = f"{nuevo_nombre}. Coleccionable centrado en {personaje_txt or franquicia or 'un personaje destacado'}, adecuado para ampliar colecciones temáticas y crear conjuntos visualmente coherentes. Una opción interesante tanto para exposición personal como para regalo."

        elif variante == 4:
            descripcion = f"{nuevo_nombre}. Figura de colección relacionada con {franquicia or 'la cultura pop'}, pensada para fans que valoran piezas identificables, ordenadas y fáciles de combinar. Aporta variedad al conjunto y ayuda a completar líneas de colección."

        elif variante == 5:
            descripcion = f"{nuevo_nombre}. Pieza coleccionable de {personaje_txt or franquicia or 'merchandising'}, con enfoque visual y temático para quienes buscan ampliar su colección con productos reconocibles. Funciona bien como complemento dentro de una selección más amplia."

        elif variante == 6:
            descripcion = f"{nuevo_nombre}. Artículo de colección pensado para seguidores de {franquicia or 'universos populares'}, especialmente útil para completar vitrinas, estanterías o espacios dedicados a personajes y sagas favoritas."

        else:
            descripcion = f"{nuevo_nombre}. Producto coleccionable con presencia clara para exposición, regalo o ampliación de colección. Una figura pensada para fans que buscan piezas temáticas, reconocibles y fáciles de integrar con otros productos relacionados."

        descripcion_corta = ""

        if franquicia and personaje_txt:
            descripcion_corta = f"{nuevo_nombre}. Figura coleccionable de {personaje_txt} dentro del universo {franquicia}, pensada para fans y coleccionistas."
        elif franquicia:
            descripcion_corta = f"{nuevo_nombre}. Figura coleccionable del universo {franquicia}, ideal para ampliar una colección temática."
        else:
            descripcion_corta = f"{nuevo_nombre}. Figura coleccionable pensada para completar colecciones de cultura pop, cine, anime o gaming."

        # SOLO ESTO SE TOCA
        row[4] = nuevo_nombre
        row[8] = descripcion_corta
        row[9] = descripcion

        # TODO LO DEMÁS INTACTO
        row[27] = categoria
        row[28] = generar_etiquetas(nombre_original, marca, categoria)

    # GUARDAR
    with open(output_csv, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerows(rows)

    print("OK - SEO PRO DEFINITIVO")

if __name__ == "__main__":
    main()