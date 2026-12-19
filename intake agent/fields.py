"""The 16 fixed Facts of a Fact sheet, in one place (vocabulary: GLOSSARY.md)."""

CRITICAL = (
    "default_date", "claim_amount", "loan_account_number", "nesl_record_date", "npa_date",
)
OTHER = (
    "recall_notice_date", "borrower_name", "lender_name", "sanctioned_amount", "disbursal_date",
    "interest_rate", "last_part_payment_date", "last_acknowledgment_date",
    "security_or_guarantor", "affidavit_present", "nesl_form_c_present",
)
FIELDS = CRITICAL + OTHER

DATE_FIELDS = {
    "default_date", "nesl_record_date", "npa_date", "recall_notice_date", "disbursal_date",
    "last_part_payment_date", "last_acknowledgment_date",
}
AMOUNT_FIELDS = {"claim_amount", "sanctioned_amount"}
PRESENCE_FIELDS = {"affidavit_present", "nesl_form_c_present"}

UNKNOWN = "UNKNOWN"
