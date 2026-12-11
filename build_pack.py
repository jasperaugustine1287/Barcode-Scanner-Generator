from pathlib import Path
import csv, json, re, sys
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from barcode_logic_scanner import create_barcode_image, decode_barcode_image

# 100 sample products across ten categories. Prices are illustrative INR values.
products = [
    # Food (1-10)
    ("Basmati Rice 1kg", "Food", "145"),
    ("Wheat Flour 1kg", "Food", "48"),
    ("Masala Oats 500g", "Food", "110"),
    ("Salted Potato Chips", "Food", "20"),
    ("Dark Chocolate Bar", "Food", "90"),
    ("Peanut Butter 340g", "Food", "185"),
    ("Tomato Ketchup 500g", "Food", "125"),
    ("Instant Noodles Pack", "Food", "15"),
    ("Corn Flakes 500g", "Food", "175"),
    ("Mixed Dal 1kg", "Food", "135"),
    # Electronics (11-20)
    ("Bluetooth Speaker", "Electronics", "1499"),
    ("Wireless Mouse", "Electronics", "599"),
    ("USB-C Cable 1m", "Electronics", "299"),
    ("Power Bank 10000mAh", "Electronics", "1299"),
    ("LED Bulb 9W", "Electronics", "120"),
    ("Wired Earphones", "Electronics", "399"),
    ("Computer Keyboard", "Electronics", "799"),
    ("Smartphone Charger", "Electronics", "699"),
    ("USB Flash Drive 32GB", "Electronics", "449"),
    ("Desk Fan", "Electronics", "1599"),
    # Fruits (21-30)
    ("Apple 1kg", "Fruits", "180"),
    ("Banana 1 Dozen", "Fruits", "60"),
    ("Orange 1kg", "Fruits", "90"),
    ("Mango 1kg", "Fruits", "140"),
    ("Green Grapes 500g", "Fruits", "75"),
    ("Watermelon 1 Piece", "Fruits", "55"),
    ("Pomegranate 1kg", "Fruits", "220"),
    ("Papaya 1 Piece", "Fruits", "50"),
    ("Pineapple 1 Piece", "Fruits", "65"),
    ("Guava 1kg", "Fruits", "80"),
    # Cosmetics (31-40)
    ("Aloe Vera Face Gel", "Cosmetics", "149"),
    ("Moisturising Cream 100ml", "Cosmetics", "220"),
    ("Sunscreen SPF 50", "Cosmetics", "399"),
    ("Herbal Shampoo 180ml", "Cosmetics", "175"),
    ("Coconut Hair Oil 200ml", "Cosmetics", "125"),
    ("Face Wash 100ml", "Cosmetics", "160"),
    ("Lip Balm Strawberry", "Cosmetics", "99"),
    ("Body Lotion 200ml", "Cosmetics", "249"),
    ("Neem Soap 100g", "Cosmetics", "45"),
    ("Talcum Powder 100g", "Cosmetics", "110"),
    # Clothes (41-50)
    ("Cotton T-Shirt Small", "Clothes", "399"),
    ("Cotton T-Shirt Medium", "Clothes", "399"),
    ("Cotton T-Shirt Large", "Clothes", "399"),
    ("Denim Jeans 32", "Clothes", "1199"),
    ("Denim Jeans 34", "Clothes", "1199"),
    ("Formal Shirt Medium", "Clothes", "899"),
    ("Casual Kurta Medium", "Clothes", "699"),
    ("Sports Shorts Medium", "Clothes", "449"),
    ("Cotton Socks Pair", "Clothes", "99"),
    ("Baseball Cap", "Clothes", "249"),
    # Beverages (51-60)
    ("Mineral Water 1L", "Beverages", "20"),
    ("Orange Juice 1L", "Beverages", "120"),
    ("Apple Juice 1L", "Beverages", "125"),
    ("Cold Coffee 200ml", "Beverages", "35"),
    ("Green Tea 25 Bags", "Beverages", "160"),
    ("Filter Coffee 200g", "Beverages", "190"),
    ("Lemon Iced Tea 500ml", "Beverages", "45"),
    ("Mango Drink 500ml", "Beverages", "35"),
    ("Coconut Water 200ml", "Beverages", "40"),
    ("Buttermilk 500ml", "Beverages", "25"),
    # Home & Kitchen (61-70)
    ("Stainless Steel Bottle", "Home & Kitchen", "350"),
    ("Ceramic Coffee Mug", "Home & Kitchen", "180"),
    ("Lunch Box 800ml", "Home & Kitchen", "299"),
    ("Nonstick Frying Pan", "Home & Kitchen", "799"),
    ("Dinner Plate Set", "Home & Kitchen", "499"),
    ("Cotton Bath Towel", "Home & Kitchen", "299"),
    ("Plastic Storage Box", "Home & Kitchen", "220"),
    ("Floor Cleaning Mop", "Home & Kitchen", "399"),
    ("LED Desk Lamp", "Home & Kitchen", "650"),
    ("Insulated Flask 750ml", "Home & Kitchen", "599"),
    # Stationery (71-80)
    ("A5 Notebook 200 Pages", "Stationery", "80"),
    ("Blue Ball Pen", "Stationery", "10"),
    ("HB Pencil Pack of 10", "Stationery", "45"),
    ("Geometry Box", "Stationery", "120"),
    ("Permanent Marker Black", "Stationery", "35"),
    ("Sticky Notes Pack", "Stationery", "55"),
    ("A4 Paper Ream", "Stationery", "280"),
    ("Colour Pencil Set", "Stationery", "150"),
    ("Glue Stick 15g", "Stationery", "30"),
    ("Plastic Ruler 30cm", "Stationery", "20"),
    # Sports (81-90)
    ("Cricket Tennis Ball", "Sports", "60"),
    ("Football Size 5", "Sports", "599"),
    ("Badminton Racket", "Sports", "799"),
    ("Skipping Rope", "Sports", "149"),
    ("Yoga Mat", "Sports", "499"),
    ("Gym Hand Gripper", "Sports", "199"),
    ("Basketball Size 7", "Sports", "899"),
    ("Sports Water Bottle", "Sports", "199"),
    ("Table Tennis Balls 6 Pack", "Sports", "99"),
    ("Wrist Sweatband Pair", "Sports", "120"),
    # Toys (91-100)
    ("Building Blocks Set", "Toys", "499"),
    ("Toy Car Die Cast", "Toys", "149"),
    ("Teddy Bear Small", "Toys", "299"),
    ("Wooden Puzzle", "Toys", "249"),
    ("Remote Control Car", "Toys", "1299"),
    ("Colourful Yo-Yo", "Toys", "79"),
    ("Doll Set", "Toys", "399"),
    ("Toy Train Set", "Toys", "899"),
    ("Rubik Cube 3x3", "Toys", "120"),
    ("Kids Drawing Kit", "Toys", "199"),
]

assert len(products) == 100, len(products)

catalog = {}
records = []
barcode_dir = ROOT / "barcodes"
barcode_dir.mkdir(exist_ok=True)
for product_id, (name, category, price) in enumerate(products, start=1):
    catalog[str(product_id)] = {"name": name, "price": price, "category": category}
    slug = re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_")
    filename = f"barcode_{product_id:03d}_{slug}.png"
    image = create_barcode_image(product_id, name)
    image.save(barcode_dir / filename)
    records.append({
        "product_id": product_id,
        "name": name,
        "category": category,
        "price_inr": price,
        "barcode_file": f"barcodes/{filename}",
    })

(ROOT / "products.json").write_text(json.dumps(catalog, ensure_ascii=False, indent=2), encoding="utf-8")
with (ROOT / "products.csv").open("w", newline="", encoding="utf-8-sig") as f:
    writer = csv.DictWriter(f, fieldnames=["product_id", "name", "category", "price_inr", "barcode_file"])
    writer.writeheader(); writer.writerows(records)

# Create a visual index/contact sheet: 4 columns x 25 rows.
thumb_w, thumb_h = 420, 116
cols, rows = 4, 25
sheet = Image.new("RGB", (cols * thumb_w, rows * thumb_h), "white")
draw = ImageDraw.Draw(sheet)
try:
    font = ImageFont.truetype("DejaVuSans.ttf", 15)
except OSError:
    font = ImageFont.load_default()
for i, rec in enumerate(records):
    x = (i % cols) * thumb_w
    y = (i // cols) * thumb_h
    draw.text((x + 8, y + 3), f"{rec['product_id']:03d}  {rec['name']}  |  {rec['category']}  |  Rs.{rec['price_inr']}", fill="black", font=font)
    im = Image.open(ROOT / rec["barcode_file"]).convert("RGB")
    im.thumbnail((thumb_w - 16, 88))
    sheet.paste(im, (x + 8, y + 24))
    draw.rectangle((x, y, x + thumb_w - 1, y + thumb_h - 1), outline=(190,190,190), width=1)
sheet.save(ROOT / "barcode_contact_sheet.jpg", quality=90)

# Create an all-in-one scanner verification script.
script = r'''"""Batch-scan all 100 barcode PNG files and match each decoded ID to products.json."""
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
'''
(ROOT / "scan_all_barcodes.py").write_text(script, encoding="utf-8")

readme = '''DIGITAL SYSTEM DESIGN — 100-PRODUCT BARCODE PACK
================================================

CONTENTS
- barcode_logic_scanner.py : desktop barcode encoder/scanner application
- products.json             : catalogue used by the scanner to look up details
- products.csv              : easy-to-read spreadsheet-compatible catalogue
- barcodes/                 : 100 individual barcode PNG images
- scan_all_barcodes.py      : automatically scans all barcode PNGs in one run
- scan_results.csv          : result of the automatic batch scan
- barcode_contact_sheet.jpg : visual index of all 100 barcodes

HOW TO RUN THE DESKTOP SCANNER (WINDOWS)
1. Extract this ZIP file into a normal folder.
2. Install Python 3.9 or newer.
3. Open Command Prompt in the extracted folder.
4. Install Pillow:  py -m pip install pillow
5. Launch the scanner:  py barcode_logic_scanner.py
6. Choose “Load & Scan Image...” and select any PNG from the barcodes folder.
7. To scan the entire collection automatically, click “Scan All Barcodes in
   Folder...” and choose the barcodes folder. The app checks every image and
   writes scan_results.csv into that folder.
8. The scanner decodes each barcode ID and looks up the matching product name,
   category and price in products.json.

AUTOMATICALLY TEST ALL 100 BARCODES
Run this command in the extracted folder:
    py scan_all_barcodes.py
Expected output:
    AUTOMATIC BATCH SCAN: 100/100 SUCCESS; 0 FAILED
The script scans every PNG in barcodes/ and writes scan_results.csv.

PROJECT FORMAT NOTES
- This pack uses the exact custom barcode format expected by the supplied
  barcode_logic_scanner.py application.
- Product IDs are 1 through 100 (within the scanner's supported 0–255 range).
- Each barcode stores its product ID using an 8-bit value protected by
  Hamming(13,8) SECDED parity bits, with start/stop guard patterns.
- Product details are looked up from products.json after decoding the ID.
- Prices are sample illustrative prices in Indian rupees (INR), not live retail prices.
- This is a student-project barcode format, not UPC/EAN, and image scanning
  works best with the complete, clear, straight PNG files supplied here.

LOGIC-GATE DEMONSTRATION
The Python model uses AND, OR and NOT operations to construct XOR logic.
XOR networks calculate and check Hamming parity. The scanner reads each dark
module as 1 and light module as 0, validates the guard patterns, checks parity,
recovers the product ID and retrieves its catalogue entry.
'''
(ROOT / "README.txt").write_text(readme, encoding="utf-8")
(ROOT / "RUN_ME_FIRST.txt").write_text(
    "1) Install Pillow: py -m pip install pillow\n"
    "2) Run desktop app: py barcode_logic_scanner.py\n"
    "3) Automatically scan/test all 100 images: py scan_all_barcodes.py\n"
    "Expected batch result: 100/100 SUCCESS; 0 FAILED\n", encoding="utf-8")
(ROOT / "requirements.txt").write_text("Pillow>=9.0\n", encoding="utf-8")

# Verify every generated barcode using exactly the decoder used by the app.
for rec in records:
    decoded = decode_barcode_image(Image.open(ROOT / rec["barcode_file"]))
    assert decoded["product_id"] == rec["product_id"], (rec, decoded)
print(f"Generated {len(records)} barcodes across {len(set(p[1] for p in products))} categories.")
