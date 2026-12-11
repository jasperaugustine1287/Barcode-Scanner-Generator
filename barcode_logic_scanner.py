"""Barcode Encoder & Logic-Gate Scanner (Student Project)

A small desktop application that:
1. Stores product information in a local JSON catalogue.
2. Encodes an 8-bit product ID as a custom 1-D black/white barcode.
3. Uses a Hamming(13,8) SECDED code for parity and error correction.
4. Scans a straight barcode image and decodes it through simulated logic gates.

Requirements: Python 3.9+ and Pillow (`python -m pip install pillow`).
The GUI uses Tkinter (included with most Python installations).
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Dict, List, Tuple
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageDraw, ImageOps, ImageTk

APP_DIR = Path(__file__).resolve().parent
CATALOG_FILE = APP_DIR / "products.json"
BARCODE_DIR = APP_DIR / "barcodes"

# The barcode has 8 start bits + 13 protected data bits + 8 stop bits.
START_GUARD = "10101011"
STOP_GUARD = "11010100"
BARCODE_BITS = len(START_GUARD) + 13 + len(STOP_GUARD)
MODULE_PIXELS = 12
BAR_HEIGHT = 84
QUIET_MODULES = 5

DEFAULT_PRODUCTS = {
    "1": {"name": "USB-C Cable", "price": "299", "category": "Accessories"},
    "2": {"name": "Wireless Mouse", "price": "599", "category": "Computer Accessories"},
    "3": {"name": "A5 Notebook", "price": "80", "category": "Stationery"},
    "4": {"name": "LED Bulb 9W", "price": "120", "category": "Electrical"},
    "5": {"name": "Water Bottle 1L", "price": "250", "category": "Home & Kitchen"},
}


# ---------------------------------------------------------------------------
# Basic logic gates. XOR is deliberately built from AND, OR and NOT gates.
# All gate inputs and outputs are binary integers: 0 or 1.
# ---------------------------------------------------------------------------
def AND(a: int, b: int) -> int:
    return int(bool(a) and bool(b))


def OR(a: int, b: int) -> int:
    return int(bool(a) or bool(b))


def NOT(a: int) -> int:
    return int(not bool(a))


def XOR(a: int, b: int) -> int:
    # A XOR B = (A OR B) AND NOT(A AND B)
    return AND(OR(a, b), NOT(AND(a, b)))


def xor_all(values: List[int]) -> int:
    result = 0
    for value in values:
        result = XOR(result, value)
    return result


# ---------------------------------------------------------------------------
# Hamming(13,8): 8 data bits, 4 Hamming parity bits, 1 overall parity bit.
# This is SECDED: it corrects any one-bit error and detects any two-bit error.
# ---------------------------------------------------------------------------
DATA_POSITIONS = [3, 5, 6, 7, 9, 10, 11, 12]
PARITY_POSITIONS = [1, 2, 4, 8]


def encode_hamming_13_8(product_id: int) -> List[int]:
    if not 0 <= product_id <= 255:
        raise ValueError("Product ID must be between 001 and 255.")

    data_bits = [int(bit) for bit in f"{product_id:08b}"]
    code = [0] * 14  # use positions 1..13; index 0 is unused

    for bit, position in zip(data_bits, DATA_POSITIONS):
        code[position] = bit

    # Even parity: each parity bit makes its selected group XOR to zero.
    for parity_position in PARITY_POSITIONS:
        covered = [code[pos] for pos in range(1, 13) if pos & parity_position]
        code[parity_position] = xor_all(covered)

    # Overall even parity across positions 1..13.
    code[13] = xor_all(code[1:13])
    return code[1:14]


def decode_hamming_13_8(received: List[int]) -> Tuple[int, str, int, int]:
    if len(received) != 13 or any(bit not in (0, 1) for bit in received):
        raise ValueError("The protected barcode data must contain 13 binary bits.")

    code = [0] + received[:]
    syndrome = 0
    for parity_position in PARITY_POSITIONS:
        check = xor_all([code[pos] for pos in range(1, 13) if pos & parity_position])
        if check:
            syndrome |= parity_position

    overall_check = xor_all(code[1:14])
    correction_position = 0

    if syndrome == 0 and overall_check == 0:
        status = "No error detected"
    elif syndrome != 0 and overall_check == 1:
        if syndrome > 12:
            raise ValueError("Invalid parity syndrome; the barcode may be damaged.")
        code[syndrome] = NOT(code[syndrome])
        correction_position = syndrome
        status = f"One-bit error corrected at Hamming position {syndrome}"
    elif syndrome == 0 and overall_check == 1:
        code[13] = NOT(code[13])
        correction_position = 13
        status = "One-bit error corrected in overall parity bit (position 13)"
    else:
        raise ValueError("Two-bit error detected. Please scan the barcode again.")

    data_bits = [code[position] for position in DATA_POSITIONS]
    product_id = int("".join(str(bit) for bit in data_bits), 2)
    return product_id, status, syndrome, overall_check


def make_barcode_bits(product_id: int) -> str:
    protected = "".join(str(bit) for bit in encode_hamming_13_8(product_id))
    return START_GUARD + protected + STOP_GUARD


# ---------------------------------------------------------------------------
# Barcode image generation and optical-style image reading.
# A black module represents 1; a white module represents 0.
# ---------------------------------------------------------------------------
def create_barcode_image(product_id: int, product_name: str) -> Image.Image:
    bits = make_barcode_bits(product_id)
    total_modules = len(bits) + 2 * QUIET_MODULES
    width = total_modules * MODULE_PIXELS
    height = 132
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)

    x = QUIET_MODULES * MODULE_PIXELS
    y_top = 12
    y_bottom = y_top + BAR_HEIGHT
    for bit in bits:
        if bit == "1":
            draw.rectangle(
                [x, y_top, x + MODULE_PIXELS - 1, y_bottom - 1],
                fill="black",
            )
        x += MODULE_PIXELS

    # Human-readable caption is below the scan area, not part of the encoded bits.
    caption = f"ID {product_id:03d}  |  {product_name[:34]}"
    draw.text((QUIET_MODULES * MODULE_PIXELS, 105), caption, fill="black")
    return image


def read_barcode_image(image: Image.Image) -> Tuple[str, int, int]:
    """Read our custom barcode from a clear, horizontal image.

    Returns (bit_string, estimated_module_width, sampled_y).
    The first start-guard bar is one module wide, so its run length estimates
    the module pitch. The scan line is tested at several heights to make the
    reader tolerant of modest cropping.
    """
    gray = ImageOps.exif_transpose(image).convert("L")
    width, height = gray.size
    if width < 80 or height < 20:
        raise ValueError("Image is too small to contain a readable barcode.")

    # Try several horizontal scan lines; caption text is below the bar area.
    candidate_ys = sorted({
        max(0, min(height - 1, int(height * fraction)))
        for fraction in (0.30, 0.40, 0.50, 0.60, 0.70)
    })

    best_error = None
    for y in candidate_ys:
        row = [gray.getpixel((x, y)) for x in range(width)]
        dark = [value < 145 for value in row]

        try:
            start_x = next(index for index, value in enumerate(dark) if value)
        except StopIteration:
            continue

        # The first guard begins with 1,0, so its first dark run is one module.
        run_end = start_x
        while run_end < width and dark[run_end]:
            run_end += 1
        module_width = run_end - start_x
        if module_width < 2:
            continue

        sampled = []
        for bit_index in range(BARCODE_BITS):
            sample_x = int(round(start_x + (bit_index + 0.5) * module_width))
            if sample_x < 0 or sample_x >= width:
                sampled = []
                break
            sampled.append("1" if gray.getpixel((sample_x, y)) < 145 else "0")

        if len(sampled) != BARCODE_BITS:
            continue

        bits = "".join(sampled)
        if bits.startswith(START_GUARD) and bits.endswith(STOP_GUARD):
            return bits, module_width, y

        # If a sample line happens to cross noise, remember a useful diagnostic.
        if best_error is None:
            best_error = f"Barcode guards did not match on scan line y={y}."

    if best_error:
        raise ValueError(best_error + " Use a clear, straight barcode image.")
    raise ValueError("No barcode found. Use a clear image with the full barcode visible.")


def decode_barcode_image(image: Image.Image) -> Dict[str, object]:
    bits, module_width, sampled_y = read_barcode_image(image)
    if bits[:8] != START_GUARD or bits[-8:] != STOP_GUARD:
        raise ValueError("Start/stop guard mismatch.")

    protected = [int(bit) for bit in bits[8:21]]
    product_id, correction, syndrome, overall_check = decode_hamming_13_8(protected)
    return {
        "product_id": product_id,
        "correction": correction,
        "syndrome": syndrome,
        "overall_check": overall_check,
        "module_width": module_width,
        "sampled_y": sampled_y,
        "bits": bits,
    }


# ---------------------------------------------------------------------------
# Local product catalogue.
# ---------------------------------------------------------------------------
def load_catalog() -> Dict[str, Dict[str, str]]:
    if not CATALOG_FILE.exists():
        return DEFAULT_PRODUCTS.copy()
    try:
        with CATALOG_FILE.open("r", encoding="utf-8") as file:
            data = json.load(file)
        if isinstance(data, dict):
            return data
    except (OSError, json.JSONDecodeError):
        pass
    return DEFAULT_PRODUCTS.copy()


def save_catalog(catalog: Dict[str, Dict[str, str]]) -> None:
    with CATALOG_FILE.open("w", encoding="utf-8") as file:
        json.dump(catalog, file, indent=2, ensure_ascii=False)


# ---------------------------------------------------------------------------
# Desktop application.
# ---------------------------------------------------------------------------
class BarcodeApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Digital System Design — Logic Gate Barcode Scanner")
        self.root.geometry("980x720")
        self.root.minsize(850, 650)

        self.catalog = load_catalog()
        self.current_image: Image.Image | None = None
        self.preview_photo = None
        self.last_barcode_path: Path | None = None

        self._build_ui()
        self._show_gate_notes()

    def _build_ui(self) -> None:
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        header = ttk.Frame(self.root, padding=(14, 12))
        header.pack(fill="x", padx=0, pady=10)
        ttk.Label(
            header,
            text="BARCODE ENCODER & LOGIC-GATE SCANNER",
            font=("Arial", 17, "bold"),
        ).pack(anchor="w")
        ttk.Label(
            header,
            text="Product ID → Hamming Parity Encoder → Barcode Image → Optical scan → Logic-Gate Decoder",
            font=("Arial", 9),
        ).pack(anchor="w", pady=(4, 0))

        form = ttk.LabelFrame(self.root, text="  1. Product information / Encoder", padding=10)
        form.pack(fill="x", padx=0, pady=(0, 10))

        self.id_var = tk.StringVar(value=" ")
        self.name_var = tk.StringVar(value=" ")
        self.price_var = tk.StringVar(value=" ")
        self.category_var = tk.StringVar(value=" ")

        fields = [
            ("Product ID (0–255)", self.id_var, 15),
            ("Product name", self.name_var, 28),
            ("Price (₹)", self.price_var, 14),
            ("Category", self.category_var, 22),
        ]
        for col, (label, variable, width) in enumerate(fields):
            cell = ttk.Frame(form)
            cell.grid(row=0, column=col, sticky="w", padx=(0, 10))
            ttk.Label(cell, text=label).pack(anchor="w")
            ttk.Entry(cell, textvariable=variable, width=width).pack(anchor="w", pady=(3, 0))

        ttk.Button(form, text="Encode + Save Barcode PNG", command=self.encode_product).grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(12, 0)
        )
        ttk.Button(form, text="Scan Current Barcode", command=self.scan_current).grid(
            row=1, column=2, sticky="w", pady=(12, 0)
        )
        ttk.Button(form, text="Load & Scan Image…", command=self.load_and_scan).grid(
            row=1, column=3, sticky="w", pady=(12, 0)
        )
        ttk.Button(form, text="Scan All Barcodes in Folder…", command=self.scan_folder).grid(
            row=2, column=0, columnspan=3, sticky="w", pady=(10, 0)
        )

        body = ttk.Frame(self.root, padding=(0, 0, 0, 10))
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        preview_box = ttk.LabelFrame(body, text="  2. Barcode Image", padding=10)
        preview_box.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        self.preview_label = ttk.Label(
            preview_box,
            text="Generate a barcode or load an existing barcode image.",
            anchor="center",
            justify="center",
        )
        self.preview_label.pack(fill="both", expand=True)
        self.path_label = ttk.Label(preview_box, text="", wraplength=420)
        self.path_label.pack(fill="x", pady=(8, 0))

        result_box = ttk.LabelFrame(body, text="3. Scanner / Logic-Gate Output", padding=10)
        result_box.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        self.result_text = tk.Text(result_box, wrap="word", height=20, font=("Consolas", 9))
        self.result_text.pack(fill="both", expand=True)
        self.result_text.configure(state="disabled")

        footer = ttk.Label(
            self.root,
            text="Product details are retrieved from the local catalogue using the decoded ID.",
            padding=(14, 5),
            font=("Arial", 8),
        )
        footer.pack(fill="x")

    def _set_result(self, text: str) -> None:
        self.result_text.configure(state="normal")
        self.result_text.delete("1.0", "end")
        self.result_text.insert("1.0", text)
        self.result_text.configure(state="disabled")

    def _show_gate_notes(self) -> None:
        self._set_result(
            "LOGIC-GATE MODEL\n"
            "────────────────────────────\n"
            "AND: A·B     OR: A+B     NOT: Ā\n"
            "XOR: (A+B)·NOT(A·B)\n\n"
            "ENCODER\n"
            "1. Convert Product ID to 8 binary data bits.\n"
            "2. XOR networks calculate 4 Hamming parity bits.\n"
            "3. A further XOR network calculates overall parity.\n"
            "4. Start guard + 13 protected bits + stop guard are drawn as bars.\n\n"
            "SCANNER / DECODER\n"
            "1. Image pixels act as the optical sensor input.\n"
            "2. Dark module = 1; light module = 0.\n"
            "3. AND/OR/NOT construct XOR parity-check logic.\n"
            "4. The syndrome identifies a one-bit error; the decoder corrects it.\n"
            "5. The recovered 8-bit ID retrieves the product record.\n\n"
            "Enter product details and select “Encode + Save Barcode PNG”."
        )

    def _display_image(self, image: Image.Image) -> None:
        self.current_image = image.copy()
        preview = image.copy()
        preview.thumbnail((450, 260))
        self.preview_photo = ImageTk.PhotoImage(preview)
        self.preview_label.configure(image=self.preview_photo, text="")

    def encode_product(self) -> None:
        try:
            product_id = int(self.id_var.get().strip())
            if not 0 <= product_id <= 255:
                raise ValueError("Product ID must be from 0 to 255.")
            name = self.name_var.get().strip()
            price = self.price_var.get().strip()
            category = self.category_var.get().strip()
            if not name:
                raise ValueError("Enter a product name.")
            if not price:
                raise ValueError("Enter a price (or enter 0).")
            if not category:
                category = "General"

            self.catalog[str(product_id)] = {
                "name": name,
                "price": price,
                "category": category,
            }
            save_catalog(self.catalog)

            image = create_barcode_image(product_id, name)
            BARCODE_DIR.mkdir(parents=True, exist_ok=True)
            path = BARCODE_DIR / f"barcode_{product_id:03d}.png"
            image.save(path)
            self.last_barcode_path = path
            self._display_image(image)
            self.path_label.configure(text=f"Saved: {path}")

            code = make_barcode_bits(product_id)
            parity_bits = code[8:21]
            self._set_result(
                "ENCODING COMPLETE\n"
                "────────────────────────────\n"
                f"Product: {name}\n"
                f"Product ID: {product_id}\n"
                f"8-bit ID: {product_id:08b}\n"
                f"Hamming(13,8) code: {parity_bits}\n"
                f"Full barcode bits: {code}\n\n"
                "GATE OPERATIONS\n"
                "• XOR gates calculate even-parity bits.\n"
                "• AND, OR and NOT gates form each XOR function.\n"
                "• The parity network protects the product ID against a one-bit reading error.\n\n"
                f"Product catalogue saved to:\n{CATALOG_FILE}\n\n"
                f"Barcode image saved to:\n{path}"
            )
        except (ValueError, OSError) as error:
            messagebox.showerror("Cannot encode product", str(error))

    def scan_current(self) -> None:
        if self.current_image is None:
            messagebox.showinfo("No barcode", "Generate or load a barcode image first.")
            return
        self._decode_and_show(self.current_image)

    def load_and_scan(self) -> None:
        filename = filedialog.askopenfilename(
            title="Choose a barcode image",
            filetypes=[("Image files", "*.png *.jpg *.jpeg *.bmp *.tif *.tiff"), ("All files", "*.*")],
        )
        if not filename:
            return
        try:
            image = Image.open(filename)
            self._display_image(image)
            self.path_label.configure(text=f"Loaded: {filename}")
            self._decode_and_show(image)
        except (OSError, ValueError) as error:
            messagebox.showerror("Cannot open image", str(error))

    def scan_folder(self) -> None:
        """Automatically decode every image in a selected barcode folder."""
        folder = filedialog.askdirectory(title="Choose the folder containing barcode images")
        if not folder:
            return

        image_extensions = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}
        paths = sorted(
            path for path in Path(folder).iterdir()
            if path.is_file() and path.suffix.lower() in image_extensions
        )
        if not paths:
            messagebox.showinfo("No barcode images", "The selected folder contains no supported image files.")
            return

        rows = []
        for path in paths:
            try:
                with Image.open(path) as image:
                    result = decode_barcode_image(image)
                product_id = str(result["product_id"])
                product = self.catalog.get(product_id)
                if not product:
                    raise ValueError(f"Decoded product ID {product_id} is missing from products.json")
                rows.append({
                    "barcode_file": path.name,
                    "product_id": product_id,
                    "product_name": product.get("name", "Unknown"),
                    "category": product.get("category", "Not listed"),
                    "price_inr": product.get("price", "Not listed"),
                    "scan_status": "SUCCESS",
                    "error_status": result["correction"],
                })
            except Exception as error:
                rows.append({
                    "barcode_file": path.name,
                    "product_id": "",
                    "product_name": "",
                    "category": "",
                    "price_inr": "",
                    "scan_status": "FAILED",
                    "error_status": str(error),
                })

        report_path = Path(folder) / "scan_results.csv"
        fieldnames = ["barcode_file", "product_id", "product_name", "category", "price_inr", "scan_status", "error_status"]
        try:
            with report_path.open("w", newline="", encoding="utf-8-sig") as report_file:
                writer = csv.DictWriter(report_file, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)
        except OSError as error:
            messagebox.showerror("Cannot save scan report", str(error))
            return

        success_count = sum(row["scan_status"] == "SUCCESS" for row in rows)
        failed_count = len(rows) - success_count
        lines = [
            "AUTOMATIC FOLDER SCAN COMPLETE",
            "────────────────────────────",
            f"Total images: {len(rows)}",
            f"Successful: {success_count}",
            f"Failed: {failed_count}",
            f"CSV report: {report_path}",
            "",
            "SCANNED PRODUCT DETAILS",
        ]
        for row in rows:
            if row["scan_status"] == "SUCCESS":
                lines.append(
                    f"ID {int(row['product_id']):03d} | {row['product_name']} | "
                    f"{row['category']} | ₹{row['price_inr']} | SUCCESS"
                )
            else:
                lines.append(f"{row['barcode_file']} | FAILED | {row['error_status']}")
        self._set_result("\n".join(lines))
        self.path_label.configure(text=f"Batch scan completed: {success_count}/{len(rows)} successful. Report: {report_path}")
        messagebox.showinfo(
            "Batch scan finished",
            f"Scanned {len(rows)} image(s): {success_count} successful, {failed_count} failed.\n\nReport saved to:\n{report_path}",
        )

    def _decode_and_show(self, image: Image.Image) -> None:
        try:
            result = decode_barcode_image(image)
            product_id = int(result["product_id"])
            product = self.catalog.get(str(product_id))

            output = (
                "SCAN SUCCESSFUL\n"
                "────────────────────────────\n"
                f"Start guard: {START_GUARD}  [valid]\n"
                f"Stop guard:  {STOP_GUARD}  [valid]\n"
                f"Decoded protected data: {result['bits'][8:21]}\n"
                f"Syndrome: {result['syndrome']:04b}\n"
                f"Overall parity check: {result['overall_check']}\n"
                f"Error status: {result['correction']}\n"
                f"Estimated module width: {result['module_width']} pixels\n"
                f"Sample row: y={result['sampled_y']}\n\n"
                "DECODER OUTPUT\n"
                f"Product ID: {product_id} ({product_id:08b})\n\n"
            )
            if product:
                output += (
                    "PRODUCT INFORMATION\n"
                    f"Name: {product.get('name', 'Unknown')}\n"
                    f"Price: ₹{product.get('price', 'Not listed')}\n"
                    f"Category: {product.get('category', 'Not listed')}\n\n"
                    "The decoded ID matched a record in products.json."
                )
            else:
                output += (
                    "PRODUCT NOT IN CATALOGUE\n"
                    "The barcode was decoded, but this ID has no product record.\n"
                    "Enter the same ID and product details in the encoder, then save it."
                )
            self._set_result(output)
        except ValueError as error:
            self._set_result(f"SCAN FAILED\n────────────────────────────\n{error}")
            messagebox.showwarning("Scan failed", str(error))


def run_self_test() -> None:
    """Quick command-line test: python barcode_logic_scanner.py --test"""
    tests = [0, 1, 2, 5, 17, 127, 255]
    for product_id in tests:
        original = encode_hamming_13_8(product_id)
        decoded, status, _, _ = decode_hamming_13_8(original)
        assert decoded == product_id, (product_id, decoded)

        # Flip one bit and verify SECDED corrects it.
        damaged = original[:]
        damaged[4] = NOT(damaged[4])
        corrected, correction_status, _, _ = decode_hamming_13_8(damaged)
        assert corrected == product_id, (product_id, corrected)
        assert "corrected" in correction_status.lower()

        image = create_barcode_image(product_id, f"Test {product_id}")
        scan_result = decode_barcode_image(image)
        assert scan_result["product_id"] == product_id

    print("SELF-TEST PASSED: encoding, image scanning, decoding and 1-bit correction work.")


def main() -> None:
    if "--test" in sys.argv:
        run_self_test()
        return
    root = tk.Tk()
    BarcodeApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
