import csv
import sys
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

# =========================================================
# 🔥 IMPORTACIÓN DE LOGGER_CONFIG
# =========================================================
RAIZ_PROYECTO = Path(__file__).resolve().parents[1]
if str(RAIZ_PROYECTO) not in sys.path:
    sys.path.insert(0, str(RAIZ_PROYECTO))

try:
    from logger_config import setup_logger
except ImportError as e:
    print(f"❌ Error importando logger_config. Ruta buscada: {RAIZ_PROYECTO}")
    sys.exit(1)

# =========================
# LOGGER
# =========================
logger = setup_logger("phase_10_adapter")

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
# 5. DETECTAR COLUMNA DE FECHA
# =========================================================

def detect_date_col(headers):
    exact = "Meta: kume_gmc_availability_date"
    for h in headers:
        if _norm(h).lower() == exact.lower():
            return h
    for h in headers:
        if "availability_date" in _norm(h).lower():
            return h
    return None

# =========================================================
# 6. MAIN CORREGIDO
# =========================================================

def main(productos_path, packs_path, out_path):
    logger.info("🚀 INICIO FASE 10 (ADAPTADOR FINAL: PRODUCTOS + PACKS)")

    logger.info(f"📁 Productos: {productos_path}")
    logger.info(f"📁 Packs: {packs_path}")
    logger.info(f"📁 Salida: {out_path}")

    h_productos, d_productos, _ = read_csv_rows(productos_path)
    h_packs, d_packs, _ = read_csv_rows(packs_path)

    rows_productos = rows_to_dicts(h_productos, d_productos)
    rows_packs = rows_to_dicts(h_packs, d_packs)

    sku_productos = detect_sku_key(h_productos)
    sku_packs = detect_sku_key(h_packs)

    index_productos = { normalize_sku(r.get(_norm(sku_productos))): r for r in rows_productos if normalize_sku(r.get(_norm(sku_productos))) }
    index_packs = { normalize_sku(r.get(_norm(sku_packs)) or r.get("ID")): r for r in rows_packs if normalize_sku(r.get(_norm(sku_packs)) or r.get("ID")) }

    index_combinado = {**index_productos, **index_packs}
    total_sku = len(index_combinado)
    logger.info(f"📊 SKU totales (productos + packs): {total_sku}")

    date_col_productos = detect_date_col(h_productos)
    date_col_packs = detect_date_col(h_packs)

    all_skus = sorted(set(index_productos.keys()) | set(index_packs.keys()))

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
            base = index_productos.get(sku, {})
            extra = index_packs.get(sku, {})

            dt = None
            if date_col_productos:
                dt = parse_date(base.get(_norm(date_col_productos), ""))
            if not dt and date_col_packs:
                dt = parse_date(extra.get(_norm(date_col_packs), ""))

            for col in FINAL_HEADERS:
                if col in ALWAYS_EMPTY:
                    row.append("")
                elif col == "GTIN, UPC, EAN o ISBN":
                    row.append(sku)
                elif col == "Meta: kume_gmc_availability":
                    v = base.get("Meta: kume_gmc_availability", "")
                    if not _norm(v):
                        v = extra.get("Meta: kume_gmc_availability", "")
                    row.append(v)
                elif col == "Meta: kume_gmc_availability_date":
                    row.append(to_iso_full(dt))
                elif col == "Meta: kume_date":
                    row.append(to_compact(dt))
                elif col == "¿Existencias?":
                    row.append("1")
                elif col == "Inventario":
                    row.append("")
                else:
                    src = MAP_95.get(col)
                    if not src:
                        row.append("")
                    else:
                        c = find_col(h_productos, src)
                        v = base.get(_norm(c or src), "")
                        if not _norm(v):
                            c = find_col(h_productos, col)
                            v = base.get(_norm(c or col), "")
                        if not _norm(v):
                            c = find_col(h_packs, src)
                            v = extra.get(_norm(c or src), "")
                        if not _norm(v):
                            c = find_col(h_packs, col)
                            v = extra.get(_norm(c or col), "")
                        if col in ["Precio normal", "Precio rebajado"]:
                            v = _norm(v).replace(",", ".")
                        row.append(v)

            w.writerow(row)

    logger.info(f"✅ FASE 10 COMPLETADA - SKU combinados: {len(all_skus)}")
    logger.info(f"📁 Salida: {out_path}")

# =========================================================
# 7. ENTRYPOINT
# =========================================================

if __name__ == "__main__":
    if len(sys.argv) != 4:
        logger.error("USO: python phase_10_adapter_wc.py <PRODUCTOS_CSV> <PACKS_CSV> <OUTPUT_CSV>")
        sys.exit(1)

    productos_path = sys.argv[1]
    packs_path = sys.argv[2]
    out_path = sys.argv[3]

    main(productos_path, packs_path, out_path)