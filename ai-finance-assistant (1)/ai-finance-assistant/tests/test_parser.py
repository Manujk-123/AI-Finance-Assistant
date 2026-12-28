import datetime as dt

import pytest

from app.services.parser import parse_sms

CASES = [
    # text, amount, type, method, merchant
    ("Rs.1,250.00 debited from A/c XX1234 on 12-03-24 to VPA swiggy@icici (UPI Ref 4012345678). -HDFC Bank", 1250.0, "debit", "upi", "Swiggy"),
    ("Your a/c no. XXXXXX1234 is debited for Rs 450.00 on 05-Mar-24 and credited to zomato@paytm. UPI Ref No 403", 450.0, "debit", "upi", "Zomato"),
    ("INR 2,300.00 spent on HDFC Bank Card XX9876 at AMAZON on 2024-03-10. Avl Lmt: Rs 50,000", 2300.0, "debit", "card", "Amazon"),
    ("Rs 50000 credited to your a/c XX1234 on 01/03/2024 - SALARY ACME CORP. Avl bal Rs 61,234.50", 50000.0, "credit", "other", None),
    ("Dear Customer, Rs.500.00 withdrawn from ATM XX1234 on 08-03-2024. Avl Bal Rs.9,500.00", 500.0, "debit", "atm", "ATM"),
    ("Sent Rs.299.00 from Kotak Bank AC X1234 to netflix@ybl on 03-03-24. UPI Ref 4300", 299.0, "debit", "upi", "Netflix"),
    ("Rs 849 paid to Bharat Petroleum using card ending 4455 on 11 Mar 2024", 849.0, "debit", "card", "Bharat Petroleum"),
    ("₹1,99,999 credited to A/c XX1 on 3-4-25 via NEFT", 199999.0, "credit", "netbanking", None),
]


@pytest.mark.parametrize("text,amount,kind,method,merchant", CASES)
def test_fields(text, amount, kind, method, merchant):
    p = parse_sms(text)
    assert p.is_transaction
    assert (p.amount, p.txn_type, p.method) == (amount, kind, method)
    assert p.merchant == merchant


def test_balance_and_limit_are_never_mistaken_for_the_amount():
    p = parse_sms("Avl Bal Rs 90,000.00. Rs 120 debited from A/c XX1 on 1-1-25 to VPA tea@ybl")
    assert p.amount == 120.0
    assert parse_sms("Rs 500 withdrawn from ATM XX1 on 8-3-24. Avl Bal Rs.9,500.00").balance == 9500.0


def test_first_direction_word_wins():
    # "debited ... and credited to Zomato" is money OUT for the user
    assert parse_sms("Rs 450 is debited from a/c XX1 and credited to zomato@paytm on 5-3-24").txn_type == "debit"


@pytest.mark.parametrize("text", ["Your OTP is 482913. Do not share with anyone.", "Get 50% off at Dominos today!", "", "Rs 500 offer for you", "Balance enquiry successful"])
def test_non_transactions_are_rejected_with_a_reason(text):
    p = parse_sms(text)
    assert not p.is_transaction and p.reason


@pytest.mark.parametrize("text,expected", [
    ("debited Rs 10 on 05-03-24 to VPA a@ybl", dt.datetime(2024, 3, 5)),
    ("debited Rs 10 on 5/3/2024 to VPA a@ybl", dt.datetime(2024, 3, 5)),
    ("debited Rs 10 on 05-Mar-24 to VPA a@ybl", dt.datetime(2024, 3, 5)),
    ("debited Rs 10 on 2024-03-05 to VPA a@ybl", dt.datetime(2024, 3, 5)),
    ("debited Rs 10 on 31-02-2024 to VPA a@ybl", None),  # impossible date -> unknown, not a crash
])
def test_date_formats(text, expected):
    assert parse_sms(text).occurred_at == expected


@pytest.mark.parametrize("text,merchant", [
    # your own bank after "from" must never become the merchant of a debit
    ("Sent Rs.250.00 from Kotak Bank AC X1234 to Ramesh Kumar on 23-10-26. UPI Ref 4300", "Ramesh Kumar"),
    ("Sent Rs.80.00 from Kotak Bank AC X1234 to q123456@ybl on 20-10-26. UPI Ref 4300", None),
    ("Sent Rs.10.00 from Kotak Bank AC X1234 to 9876543210@ybl on 20-10-26", None),
    ("Sent Rs.95.00 from Kotak Bank AC X1234 to paytmqr281005050101abcd@paytm on 03-07-26", "Paytm QR"),
    # money in: the sender follows "from"
    ("Received Rs 500.00 in Kotak Bank AC X1234 from Rohit Sharma on 02-11-26", "Rohit Sharma"),
])
def test_merchant_is_the_payee_not_your_own_bank(text, merchant):
    p = parse_sms(text)
    assert p.is_transaction and p.merchant == merchant
