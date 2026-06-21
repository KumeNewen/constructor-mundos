import sys
import csv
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
logger = setup_logger("phase_1_5_adapter")


def fix_text(text):
    try:
        return text.encode("latin-1").decode("utf-8")
    except:
        return text


def main():
    logger.info("🚀 INICIO FASE 1.5 (ADAPTER)")

    base_path = Path.cwd()
    input_csv = base_path / sys.argv[1]
    output_csv = base_path / sys.argv[2]

    logger.info(f"📁 Input: {input_csv}")
    logger.info(f"📁 Output: {output_csv}")

    # Asegurar que el directorio de salida existe
    output_csv.parent.mkdir(parents=True, exist_ok=True)

    output_headers = """ID	Tipo	SKU	GTIN, UPC, EAN o ISBN	Nombre	Publicado	Â¿EstÃ¡ destacado?	Visibilidad en el catÃ¡logo	DescripciÃ³n corta	DescripciÃ³n	DÃ­a en que empieza el precio rebajado	DÃ­a en que termina el precio rebajado	Estado del impuesto	Clase de impuesto	Â¿Existencias?	Inventario	Cantidad de bajo inventario	Â¿Permitir reservas de productos agotados?	Â¿Vendido individualmente?	Peso (kg)	Longitud (cm)	Anchura (cm)	Altura (cm)	Â¿Permitir valoraciones de clientes?	Nota de compra	Precio rebajado	Precio normal	CategorÃ­as	Etiquetas	Clase de envÃ­o	ImÃ¡genes	LÃ­mite de descargas	DÃ­as de caducidad de la descarga	Superior	Productos agrupados	Ventas dirigidas	Ventas cruzadas	URL externa	Texto del botÃ³n	PosiciÃ³n	Marcas	Meta: kume_gmc_availability	Meta: kume_gmc_availability_date	Meta: rank_math_seo_score	Meta: woobt_disable	Meta: woobt_discount	Meta: woobt_checked_all	Meta: woobt_separately	Meta: woobt_selection	Meta: woobt_custom_qty	Meta: woobt_sync_qty	Meta: woobt_limit_each_min_default	Meta: woobt_limit_each_min	Meta: woobt_limit_each_max	Meta: woobt_layout	Meta: woobt_position	Meta: woobt_atc_button	Meta: woobt_show_this_item	Meta: woobt_before_text	Meta: woobt_after_text	Meta: cartflows_redirect_flow_id	Meta: cartflows_add_to_cart_text	Meta: qb_income_account	Meta: qb_cogs_account	Meta: qb_ia_account	Meta: qb_p_cost	Meta: _wc_facebook_sync_enabled	Meta: fb_visibility	Meta: fb_product_description	Meta: fb_rich_text_description	Meta: _wc_facebook_product_image_source	Meta: fb_brand	Meta: fb_mpn	Meta: fb_size	Meta: fb_color	Meta: fb_material	Meta: fb_pattern	Meta: fb_age_group	Meta: fb_gender	Meta: fb_product_condition	Meta: kume_type	Meta: _kume_type	Meta: kume_show_badge	Meta: _kume_show_badge	Meta: kume_badge_text	Meta: _kume_badge_text	Meta: kume_shipping	Meta: _kume_shipping	Meta: rank_math_internal_links_processed	Meta: rank_math_primary_product_brand	Meta: rank_math_primary_product_cat	Meta: woobt_ids	Meta: _wpassetcleanup_data	Meta: _wc_facebook_sync_enabled_v2	Meta: _last_change_time	Meta: kume_custom_label_0	Meta: kume_custom_label_1	Meta: kume_custom_label_2	Meta: kume_custom_label_3	Meta: kume_custom_label_4	Meta: kume_custom_label_5""".split("\t")

    output_headers = [fix_text(h) for h in output_headers]

    with open(input_csv, "r", encoding="latin-1") as f:
        lines = f.read().splitlines()

    if lines and lines[0].startswith("sep="):
        lines = lines[1:]

    reader = csv.reader(lines, delimiter=";")
    rows = list(reader)

    # Saltar DOS cabeceras
    data_rows = rows[2:]

    output_rows = [output_headers]

    for row in data_rows:
        new_row = [""] * len(output_headers)

        if len(row) > 0:  new_row[1]  = row[0]
        if len(row) > 1:  new_row[2]  = row[1]
        if len(row) > 2:  new_row[3]  = row[2]
        if len(row) > 3:  
            nombre = row[3]
            nombre = fix_text(nombre)
            new_row[4]  = nombre
        if len(row) > 4:  new_row[5]  = row[4]
        if len(row) > 5:  new_row[7]  = row[5]
        if len(row) > 6:  new_row[26] = row[6]
        if len(row) > 7:  new_row[30] = row[7]
        if len(row) > 8:  new_row[37] = row[8]
        if len(row) > 9:  new_row[41] = row[9]
        if len(row) > 10: new_row[42] = row[10]

        output_rows.append(new_row)

    with open(output_csv, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerows(output_rows)

    logger.info(f"✅ FASE 1.5 COMPLETADA - Filas procesadas: {len(data_rows)}")
    logger.info(f"📁 Salida: {output_csv}")


if __name__ == "__main__":
    main()