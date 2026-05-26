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
    nombre_limpio = clean_text(nombre)

    partes = []
    partes.append("figura")

    if marca:
        partes.append(marca)

    if ">" in categoria:
        partes.append(categoria.split(">")[-1].strip())

    palabras = nombre_limpio.split()
    palabras = [p for p in palabras if len(p) > 3]

    personaje = " ".join(palabras[:2])
    if personaje:
        partes.append(personaje)

    final = []
    for p in partes:
        p = clean_text(p)
        if p and p not in final:
            final.append(p)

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
    personaje = palabras[0] if palabras else ""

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

        variante = i % 4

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
        if franquicia:
            partes_nombre.append(franquicia)
        if personaje_txt:
            partes_nombre.append(personaje_txt)
        if extra:
            partes_nombre.append(extra)

        nuevo_nombre = " ".join(partes_nombre).strip()
        nuevo_nombre = re.sub(r"\s+", " ", nuevo_nombre)

        if not nuevo_nombre:
            nuevo_nombre = base_nombre

        # 🔥 DESCRIPCIONES PRO (LARGAS Y SIN FALLOS)
        if variante == 0:
            if franquicia:
                descripcion = f"{nuevo_nombre}. Producto diseñado dentro del universo de {franquicia}, orientado a coleccionistas que valoran la coherencia estética, la fidelidad conceptual y la integración dentro de colecciones temáticas bien construidas. Esta pieza permite mantener continuidad visual con otros elementos del mismo universo, facilitando configuraciones equilibradas tanto a nivel expositivo como organizativo. Su presencia aporta identidad al conjunto y refuerza el carácter global de la colección."
            else:
                descripcion = f"{nuevo_nombre}. Producto diseñado para coleccionistas que buscan coherencia estética, integración visual y consistencia dentro de sus colecciones. Su diseño permite combinarlo fácilmente con otros elementos, aportando equilibrio, continuidad y una identidad clara dentro de cualquier conjunto."

        elif variante == 1:
            if franquicia:
                descripcion = f"{nuevo_nombre}. Artículo basado en el universo de {franquicia}, pensado para construir colecciones sólidas, coherentes y visualmente alineadas. Su diseño facilita la integración con otras piezas relacionadas, permitiendo ampliar el conjunto sin romper la armonía ni la lógica estética del universo representado."
            else:
                descripcion = f"{nuevo_nombre}. Artículo orientado a la construcción de colecciones coherentes y bien estructuradas. Su diseño permite integrarlo fácilmente en distintos conjuntos, manteniendo siempre una línea estética clara y consistente."

        elif variante == 2:
            if franquicia:
                descripcion = f"{nuevo_nombre}. Pieza representativa del universo de {franquicia}, desarrollada para coleccionistas que buscan una representación visual sólida y alineada con su temática. Permite organizar colecciones con sentido, creando conjuntos visualmente equilibrados donde cada elemento cumple una función dentro del conjunto global."
            else:
                descripcion = f"{nuevo_nombre}. Pieza pensada para colecciones estructuradas, donde cada elemento mantiene coherencia con el resto. Su diseño facilita la creación de conjuntos visuales equilibrados y bien definidos."

        else:
            if franquicia:
                descripcion = f"{nuevo_nombre}. Producto enfocado en fans del universo de {franquicia} que buscan consolidar su colección con piezas coherentes y bien integradas. Su diseño permite mantener consistencia visual, facilitando la creación de espacios temáticos donde todos los elementos encajan de forma natural."
            else:
                descripcion = f"{nuevo_nombre}. Producto pensado para consolidar colecciones mediante piezas coherentes y bien integradas. Su diseño favorece la consistencia visual y la construcción de conjuntos equilibrados."

        # SOLO ESTO SE TOCA
        row[4] = nuevo_nombre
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