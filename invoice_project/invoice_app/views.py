from django.shortcuts import render
from django.http import HttpResponse
from django.template.loader import render_to_string
from weasyprint import HTML
import json
from datetime import datetime
import re

# Import your invoice processing functions from the same app directory
from .invoice_processor import process_image_invoice, process_pdf_invoice

def download_invoice(request):
    # For demonstration, let's assume you're processing a file named 'sample_invoice.png'
    # or 'invoice-sample.pdf' located in the project root.
    # In a real application, you would handle file uploads or dynamic file paths.
    
    # You can change this to 'invoice-sample.pdf' to test PDF processing
    file_to_process = "./invoice_app/sample_invoice.png" 

    invoice = {}
    json_output = None

    if file_to_process.lower().endswith((".png", ".jpg", ".jpeg")):
        json_output = process_image_invoice(file_to_process)
    elif file_to_process.lower().endswith(".pdf"):
        json_output = process_pdf_invoice(file_to_process)
    else:
        return HttpResponse("Unsupported file format", status=400)

    # Check for errors from the processing function
    if json_output and "error" in json.loads(json_output):
        return HttpResponse(f"Error processing invoice: {json.loads(json_output)['error']}", status=500)
    
    if json_output:
        invoice = json.loads(json_output)

    # Ensure date formats are consistent for Django's DateField (YYYY-MM-DD)
    for date_field in ['issue_date', 'due_date']:
        if date_field in invoice and invoice[date_field]:
            try:
                # Try to parse common date formats
                if re.match(r'\d{1,2}[./-]\d{1,2}[./-]\d{2,4}', invoice[date_field]):
                    # Handles MM/DD/YYYY, DD/MM/YYYY, etc.
                    # This is a basic attempt; for robust parsing, consider dateutil.parser
                    parts = re.split(r'[./-]', invoice[date_field])
                    if len(parts[2]) == 2: # If year is 2 digits, assume 20xx
                        parts[2] = '20' + parts[2]
                    invoice[date_field] = f"{parts[2]}-{parts[0].zfill(2)}-{parts[1].zfill(2)}"
                elif re.match(r'\d{8}', invoice[date_field]): # Handles 107262028 -> 2028-10-26
                    year = invoice[date_field][-4:]
                    month = invoice[date_field][:2]
                    day = invoice[date_field][2:4]
                    invoice[date_field] = f"{year}-{month}-{day}"

            except Exception as e:
                print(f"Warning: Could not parse date '{invoice[date_field]}': {e}")
                invoice[date_field] = None # Set to None if parsing fails

    # Render HTML template with context
    html_string = render_to_string("invoice_template.html", {"invoice": invoice})

    # Convert HTML → PDF
    response = HttpResponse(content_type="application/pdf")
    filename = invoice.get("invoice_id", "unknown_invoice").replace(' ', '_').replace('/', '-')
    response["Content-Disposition"] = f'attachment; filename="invoice_{filename}.pdf"'
    HTML(string=html_string).write_pdf(response)

    return response