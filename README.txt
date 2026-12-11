DIGITAL SYSTEM DESIGN — 100-PRODUCT BARCODE PACK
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
