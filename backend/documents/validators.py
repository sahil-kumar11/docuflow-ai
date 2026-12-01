from rest_framework.exceptions import ValidationError


MAX_BYTES = 20 * 1024 * 1024


def validate_pdf(file):
    if file is None:
        raise ValidationError(
            {"file": "A PDF file is required."}
        )

    if file.size > MAX_BYTES:
        raise ValidationError(
            {"file": "File must not exceed 20 MB."}
        )

    if not file.name.lower().endswith(".pdf"):
        raise ValidationError(
            {"file": "Only PDF files are allowed."}
        )

    file.seek(0)
    header = file.read(5)
    file.seek(0)

    if header != b"%PDF-":
        raise ValidationError(
            {"file": "Invalid PDF signature."}
        )
