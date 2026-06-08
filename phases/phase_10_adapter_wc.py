import csv
import sys
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation

# =========================================================
# 1. CABECERAS FINALES (SELLADAS) — EXACTAS Y EN ORDEN
# =========================================================

FINAL_HEADERS = [
"ID","Tipo","SKU","GTIN, UPC, EAN o ISBN","Nombre","Publicado","¿Está destacado?",
"Visibilidad en el catálogo","Descripción corta","Descripción",
"Día en que empieza el precio rebajado","Día en que termina el precio rebajado",
"Estado del impuesto","Clase de impuesto","¿Existencias?","Inventario",
"Cantidad de bajo inventario","¿Permitir reservas de productos agotados?",
"¿Vendido individualmente?","Peso (kg)","Longitud (cm)","Anchura (cm)","Altura (cm)",
"¿Permitir valoraciones de clientes?","Nota de compra","Precio rebajado","Precio normal",
"Categorías","Etiquetas","Clase de envío","Imágenes","Límite de descargas",
"Días de caducidad de la descarga","Superior","Productos agrupados","Ventas dirigidas",
"Ventas cruzadas","URL externa","Texto del botón","Posición","Marcas",
"Meta: kume_gmc_availability","Meta: kume_gmc_availability_date",
"Meta: _warehouse_type","Meta: _shipping_speed","Meta: _stock_type","Meta: _edition_type",
"Meta: _is_premium","Meta: _fragile_flag","Meta: _low_stock_threshold",
"Meta: _arrival_time","Meta: _free_shipping_flag","Meta: _bundle_suggestion",
"Meta: _manufacturer_region","Meta: _reserve_until",
"Meta: woobt_disable","Meta: woobt_discount","Meta: woobt_checked_all",
"Meta: woobt_separately","Meta: woobt_selection","Meta: woobt_custom_qty",
"Meta: woobt_sync_qty","Meta: woobt_limit_each_min_default","Meta: woobt_limit_each_min",
"Meta: woobt_limit_each_max","Meta: woobt_layout","Meta: woobt_position",
"Meta: woobt_atc_button","Meta: woobt_show_this_item","Meta: woobt_before_text",
"Meta: woobt_after_text","Meta: cartflows_redirect_flow_id",
"Meta: cartflows_add_to_cart_text","Meta: kume_type","Meta: _kume_type",
"Meta: kume_date","Meta: _kume_date","Meta: kume_show_badge",
"Meta: _kume_show_badge","Meta: kume_badge_text","Meta: _kume_badge_text",
"Meta: _wc_facebook_sync_enabled_v2","Meta: fb_visibility",
"Meta: fb_product_description","Meta: fb_rich_text_description",
"Meta: _wc_facebook_product_image_source","Meta: fb_brand","Meta: fb_mpn",
"Meta: fb_size","Meta: fb_color","Meta: fb_material","Meta: fb_pattern",
"Meta: fb_age_group","Meta: fb_gender","Meta: fb_product_condition",
"Meta: _last_change_time",
]

# =========================================================
# 2. UTILIDADES CSV
# =========================================================

def _norm(s):
    return "" if s is None else str(s).replace("\ufeff", "").strip()

def normalize_sku(s):
    s = _norm(s)
    if not s:
        return ""
    t = s.replace(",", ".").strip()
    if "e" in t.lower():
        try:
            n = Decimal(t)
            return format(n, "f").split(".")[0]
        except (InvalidOperation, ValueError):
            return s
    return s

def sniff_delimiter(sample):
    counts = {";": sample.count(";"), "\t": sample.count("\t"),
              ",": sample.count(","), "|": sample.count("|")}
    return max(counts, key=counts.get) if max(counts.values()) > 0 else ";"

def read_csv_rows(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        text = f.read()

    lines = text.splitlines()
    if lines and lines[0].lower().startswith("sep="):
        text = "\n".join(lines[1:])

    sample = text[:8192]
    delim = sniff_delimiter(sample)
    rows = list(csv.reader(text.splitlines(), delimiter=delim))

    if not rows:
        return [], [], delim

    rows = [r for r in rows if any(_norm(c) for c in r)]
    if not rows:
        return [], [], delim

    header = [_norm(c) for c in rows[0]]
    return header, rows[1:], delim

def rows_to_dicts(header, data):
    out = []
    for r in data:
        rr = list(r) + [""] * (len(header) - len(r))
        out.append({_norm(header[i]): rr[i] for i in range(len(header))})
    return out

def find_col(headers, wanted):
    w = _norm(wanted).lower()
    for h in headers:
        if _norm(h).lower() == w:
            return h
    return None

def detect_sku_key(headers):
    for k in ["SKU","sku","Sku","Referencia","referencia","Product SKU","product sku"]:
        c = find_col(headers, k)
        if c:
            return c
    for h in headers:
        if "sku" in _norm(h).lower():
            return h
    return "SKU"

# =========================================================
# 2.5 AVAILABILITY GLOBAL
# =========================================================

def _hkey(x):
    return _norm(x).replace("\u00A0", " ").strip().lower()

def read_gmc_meta_raw(csv_path):
    targets = ["Meta: kume_gmc_availability"]
    found = {t: "" for t in targets}
    with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
        text = f.read()

    lines = text.splitlines()
    if lines and lines[0].lower().startswith("sep="):
        text = "\n".join(lines[1:])

    sample = text[:8192]
    delim = sniff_delimiter(sample)
    rows = list(csv.reader(text.splitlines(), delimiter=delim))
    rows = [r for r in rows if any(_norm(c) for c in r)]
    if not rows:
        return found

    header_raw = rows[0]
    header_norm = [_hkey(c) for c in header_raw]
    idx_map = {header_norm[i]: i for i in range(len(header_norm))}

    for t in targets:
        k = _hkey(t)
        if k not in idx_map:
            continue
        idx = idx_map[k]
        for r in rows[1:]:
            if idx < len(r) and _norm(r[idx]):
                found[t] = r[idx].strip()
                break
    return found

# =========================================================
# 3. MAPEOS
# =========================================================

MAP_95 = {
"ID":"ID","Tipo":"Type","SKU":"SKU","Nombre":"Name","Publicado":"Published",
"¿Está destacado?":"Is featured?","Visibilidad en el catálogo":"Visibility in catalog",
"Descripción corta":"Short description","Descripción":"Description",
"Estado del impuesto":"Tax status","Clase de impuesto":"Tax class",
"¿Existencias?":"In stock?","Inventario":"Stock",
"Cantidad de bajo inventario":"Low stock amount",
"¿Permitir reservas de productos agotados?":"Backorders allowed?",
"¿Vendido individualmente?":"Sold individually?","Peso (kg)":"Weight (kg)",
"Longitud (cm)":"Length (cm)","Anchura (cm)":"Width (cm)","Altura (cm)":"Height (cm)",
"¿Permitir valoraciones de clientes?":"Allow customer reviews?",
"Nota de compra":"Purchase note","Precio rebajado":"Sale price",
"Precio normal":"Regular price","Categorías":"Categories","Etiquetas":"Tags",
"Clase de envío":"Shipping class","Imágenes":"Images",
"URL externa":"External URL","Texto del botón":"Button text",
"Posición":"Menu order","Marcas":"Brand",
}

ALWAYS_EMPTY = {
"Día en que empieza el precio rebajado","Día en que termina el precio rebajado",
"Límite de descargas","Días de caducidad de la descarga","Superior",
"Productos agrupados","Ventas dirigidas","Ventas cruzadas",
}

# =========================================================
# 4. FECHA → ISO COMPLETO + YYYYMMDD
# =========================================================

def parse_date(s):
    s = _norm(s)
    if not s:
        return None
    s = re.sub(r"[^\d/.-]", "", s)
    fmts = [
        "%Y-%m-%d","%Y/%m/%d","%Y.%m.%d",
        "%d-%m-%Y","%d/%m/%Y","%d.%m.%Y",
    ]
    for f in fmts:
        try:
            return datetime.strptime(s, f)
        except ValueError:
            pass
    m = re.match(r"(\d{4})(\d{2})(\d{2})$", s)
    if m:
        return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return None

def to_iso_full(dt):
    if not dt:
        return ""
    return dt.strftime("%Y-%m-%dT00:00:00+02:00")

def to_compact(dt):
    if not dt:
        return ""
    return dt.strftime("%Y%m%d")

# =========================================================
# 5. MAIN
# =========================================================

def main(csv_95_path, csv_5_path, out_path):

    h95, d95, _ = read_csv_rows(csv_95_path)
    h5,  d5,  _ = read_csv_rows(csv_5_path)

    rows95 = rows_to_dicts(h95, d95)
    rows5  = rows_to_dicts(h5,  d5)

    sku95 = detect_sku_key(h95)
    sku5  = detect_sku_key(h5)

    index95 = { normalize_sku(r.get(_norm(sku95))): r for r in rows95 if normalize_sku(r.get(_norm(sku95))) }
    index5  = { normalize_sku(r.get(_norm(sku5)) or r.get("ID")): r for r in rows5
                if normalize_sku(r.get(_norm(sku5)) or r.get("ID")) }

    def detect_date_col(headers):
        exact = "Meta: kume_gmc_availability_date"
        for h in headers:
            if _norm(h).lower() == exact.lower():
                return h
        for h in headers:
            if "availability_date" in _norm(h).lower():
                return h
        return None

    date_col_95 = detect_date_col(h95)
    date_col_5  = detect_date_col(h5)

    all_skus = sorted(set(index95) | set(index5))

    # ✅ ÚNICA MICRO-MEJORA: salida idéntica a WooCommerce (coma + \n)
    with open(out_path, "w", encoding="utf-8-sig", newline="\n") as f:
        w = csv.writer(
            f,
            delimiter=",",
            quoting=csv.QUOTE_ALL,
            lineterminator="\n"
        )
        w.writerow(FINAL_HEADERS)

        for sku in all_skus:
            row = []
            base = index95.get(sku, {})
            extra = index5.get(sku, {})

            dt = None
            if date_col_95:
                dt = parse_date(base.get(_norm(date_col_95), ""))
            if not dt and date_col_5:
                dt = parse_date(extra.get(_norm(date_col_5), ""))

            for col in FINAL_HEADERS:
                if col in ALWAYS_EMPTY:
                    row.append("")
                elif col == "GTIN, UPC, EAN o ISBN":
                    row.append(sku)
                elif col == "Meta: kume_gmc_availability":

                    v = base.get(
                        "Meta: kume_gmc_availability",
                        ""
                    )

                    if not _norm(v):
                        v = extra.get(
                            "Meta: kume_gmc_availability",
                            ""
                        )

                    row.append(v)
                elif col == "Meta: kume_gmc_availability_date":
                    row.append(to_iso_full(dt))
                elif col == "Meta: kume_date":
                    row.append(to_compact(dt))

                elif col == "¿Existencias?":
                    row.append("1")  # sigue mostrando que está en stock

                elif col == "Inventario":
                    row.append("")  # vacío → no gestiona inventario

                else:
                   src = MAP_95.get(col)

                   if not src:
                       row.append("")
                   else:
                       # 🔴 1. Intento en inglés (como ahora)
                       c = find_col(h95, src)
                       v = base.get(_norm(c or src), "")

                       # 🔴 2. Si falla → intento en español (columna destino)
                       if not _norm(v):
                           c = find_col(h95, col)
                           v = base.get(_norm(c or col), "")

                       # 🔴 3. Si sigue vacío → intento en CSV extra (inglés)
                       if not _norm(v):
                           c = find_col(h5, src)
                           v = extra.get(_norm(c or src), "")

                       # 🔴 4. Último intento → español en CSV extra
                       if not _norm(v):
                           c = find_col(h5, col)
                           v = extra.get(_norm(c or col), "")

                       # 🔧 FIX PRECIO
                       if col in ["Precio normal", "Precio rebajado"]:
                           v = _norm(v).replace(",", ".")

                       row.append(v)


            w.writerow(row)

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("USO: python adapter_wc.py <INPUT> <OUT>")
        sys.exit(1)

    input_csv = sys.argv[1]
    out_csv = sys.argv[2]

    main(input_csv, input_csv, out_csv)