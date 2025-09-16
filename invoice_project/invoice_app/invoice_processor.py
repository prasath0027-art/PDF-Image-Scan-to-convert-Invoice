import cv2
import pytesseract
import json
import re
from PIL import Image
import PyPDF2  # Make sure PyPDF2 is installed: pip install PyPDF2
import os

# Configure Tesseract path (make sure this points to tesseract.exe)
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'


def extract_invoice_data(text):
    """
    Extracts invoice fields from text using regex, aligning with Django model fields.
    """
    extracted_data = {
        'invoice_id': None,
        'category': None,
        'issue_date': None,
        'due_date': None,
        'unit': None,
        'owner': None,
        'property': None,
        'amount': None,
        'status': 'unpaid', # Default status as per your model
    }

    # invoice_id (formerly invoice_number) - Refined to capture only the ID
    invoice_id_match = re.search(r'(?:Invoice|Bill)\s*(?:No|Nar|Number)?\.?\s*[:#]?\s*([A-Z0-9-]+)', text, re.IGNORECASE)
    if invoice_id_match:
        extracted_data['invoice_id'] = invoice_id_match.group(1).strip()

    # issue_date (formerly date)
    issue_date_match = re.search(r'(?:Date|Issue Date)\s*[:]?\s*(\d{1,2}[./-7]?\d{1,2}[./-7]?\d{2,4})', text, re.IGNORECASE)
    if issue_date_match:
        extracted_data['issue_date'] = issue_date_match.group(1).strip()

    # due_date (new field)
    due_date_match = re.search(r'(?:Due Date|Payment Due)\s*[:]?\s*(\d{1,2}[./-]?\d{1,2}[./-]?\d{2,4})', text, re.IGNORECASE)
    if due_date_match:
        extracted_data['due_date'] = due_date_match.group(1).strip()
    else:
        extracted_data['due_date'] = None

    # amount (formerly total_amount)
    amount_match = re.search(r'(?:Total|Tat|Amount Due|Balance Due)\s*[:]?\s*[$€£]?\s*(\d{1,3}(?:[.,]\d{3})*(?:[.,]\d{2}))', text, re.IGNORECASE)
    if amount_match:
        extracted_data['amount'] = amount_match.group(1).strip().replace(',', '')

    # category (new field) - Refined to directly extract if "Category:" or "Category." is present
    category_match = re.search(r'(?:Category)[:\.]\s*([A-Za-z\s-]+)', text, re.IGNORECASE)
    if category_match:
        extracted_data['category'] = category_match.group(1).strip()
    else:
        # Fallback to keyword search if direct extraction fails
        if re.search(r'rent', text, re.IGNORECASE):
            extracted_data['category'] = 'Rent'
        elif re.search(r'utilities|electricity|water', text, re.IGNORECASE):
            extracted_data['category'] = 'Utilities'
        else:
            extracted_data['category'] = 'General' # Default category

    # vendor_name (retained for potential use, though not directly in the model) - Refined to capture only the name
    vendor_name_match = re.search(r'(?:Vendor|Supplier|Company)[:\s]*([A-Za-z0-9\s.,-]+)', text, re.IGNORECASE)
    if vendor_name_match:
        extracted_data['owner'] = vendor_name_match.group(1).strip() # Mapping to owner as discussed

    # unit, owner, property - These are highly application-specific and cannot be reliably extracted
    # from a generic invoice without more context or advanced NLP/ML models trained on specific invoice types.
    # They would likely need to be linked based on other extracted data (e.g., address, vendor name)
    # or provided manually during the invoice processing workflow.
    extracted_data['unit'] = None # Placeholder
    # extracted_data['owner'] is set by vendor_name_match
    extracted_data['property'] = None # Placeholder

    return extracted_data


def process_image_invoice(image_path):
    """
    Processes an image invoice using OpenCV + Tesseract.
    """
    try:
        img = cv2.imread(image_path)
        if img is None:
            return {"error": f"Could not open or find the image at {image_path}"}

        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        _, thresh = cv2.threshold(gray, 150, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

        text = pytesseract.image_to_string(thresh, lang='eng', config='--psm 6')
        print("\n[Image or PDF Text]")
        print(text)

        extracted_data = extract_invoice_data(text)
        return json.dumps(extracted_data, indent=4)

    except Exception as e:
        return {"error": str(e)}


def process_pdf_invoice(pdf_path):
    """
    Processes a PDF invoice using PyPDF2.
    """
    try:
        text = ""
        with open(pdf_path, "rb") as f:
            reader = PyPDF2.PdfReader(f)
            for page in reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"

        print("\n[Text from PDF]")
        print(text)

        extracted_data = extract_invoice_data(text)
        return json.dumps(extracted_data, indent=4)

    except Exception as e:
        return {"error": str(e)}


if __name__ == "__main__":
    # Example usage:
    # Create a dummy image file for testing if you don't have one
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new('RGB', (600, 300), color = (255, 255, 255))
    d = ImageDraw.Draw(img)

    f = ImageFont.load_default()
    d.text((10,10), "Invoice No: INV-2023-001", fill=(0,0,0), font=f)
    d.text((10,50), "Date: 10/26/2023", fill=(0,0,0), font=f)
    d.text((10,90), "Total: $123.45", fill=(0,0,0), font=f)
    d.text((10,130), "Vendor: Example Corp", fill=(0,0,0), font=f)
    d.text((10,170), "Due Date: 11/26/2023", fill=(0,0,0), font=f) # Added Due Date for testing
    d.text((10,210), "Category: Rent", fill=(0,0,0), font=f) # Added Category for testing
    img.save("sample_invoice.png")


    file_path = "./invoice_app/sample_invoice.png"   # change to your file, can be PDF or image

    if file_path.lower().endswith((".png", ".jpg", ".jpeg")):
        json_output = process_image_invoice(file_path)
    elif file_path.lower().endswith(".pdf"):
        json_output = process_pdf_invoice(file_path)
    else:
        json_output = {"error": "Unsupported file format"}

    print("\nJSON Output:")
    print(json_output)
