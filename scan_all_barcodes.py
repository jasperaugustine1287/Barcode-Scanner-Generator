"""Batch-scan all 100 barcode PNG files and match each decoded ID to products.json."""
from pathlib import Path
import csv, json
from PIL import Image
from barcode_logic_scanner import decode_barcode_image

ROOT = Path(__file__).resolve().parent
CATALOG = json.loads((ROOT / "products.json").read_text(encoding="utf-8"))
BARCODE_DIR = ROOT / "barcodes"
RESULTS = []
for path in sorted(BARCODE_DIR.glob("*.png")):
    try:
        decoded = decode_barcode_image(Image.open(path))
        product_id = str(decoded["product_id"])
        product = CATALOG.get(product_id)
        if not product:
            raise ValueError(f"Decoded ID {product_id} is missing from products.json")
        RESULTS.append({
            "barcode_file": path.name,
            "decoded_product_id": product_id,
            "product_name": product["name"],
            "category": product["category"],
            "price_inr": product["price"],
            "scan_status": "SUCCESS",
            "error_status": decoded["correction"],
        })
    except Exception as exc:
        RESULTS.append({
            "barcode_file": path.name,
            "decoded_product_id": "",
            "product_name": "",
            "category": "",
            "price_inr": "",
            "scan_status": "FAILED",
            "error_status": str(exc),
        })

out = ROOT / "scan_results.csv"
with out.open("w", newline="", encoding="utf-8-sig") as f:
    writer = csv.DictWriter(f, fieldnames=["barcode_file", "decoded_product_id", "product_name", "category", "price_inr", "scan_status", "error_status"])
    writer.writeheader(); writer.writerows(RESULTS)

success = sum(row["scan_status"] == "SUCCESS" for row in RESULTS)
failed = len(RESULTS) - success
print(f"AUTOMATIC BATCH SCAN: {success}/{len(RESULTS)} SUCCESS; {failed} FAILED")
print(f"Results saved to: {out.name}")
if failed:
    raise SystemExit(1)
