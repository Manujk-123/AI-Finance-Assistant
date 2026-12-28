from app.services.categorizer import categorize

# Hand-written messages (NOT produced by the training templates) with merchants the model has never seen.
HANDWRITTEN = [
    ("Rs 349 debited from a/c XX4821 to VPA zomato@paytm", "Food & Dining"),
    ("Rs 2,150 spent on card XX9876 at Big Bazaar Supermarket", "Groceries"),
    ("INR 1,299 debited to uber india on 3-3-24", "Travel"),
    ("Rs 899 paid to Hindustan Petroleum petrol bunk", "Fuel"),
    ("Rs 5,000 withdrawn from ATM XX1234 on 8-3-24", "Cash Withdrawal"),
    ("Rs 650 debited to VPA mohan.kumar@oksbi", "Transfers"),
    ("Rs 499 debited to VPA netflix@ybl", "Entertainment"),
    ("Rs 1,800 spent at Apollo Pharmacy using card XX1", "Health"),
    ("Rs 12,900 debited towards Bajaj Finserv EMI", "EMI & Loans"),
    ("Rs 1,150 debited to VPA airtel.prepaid@axl", "Bills & Utilities"),
    ("INR 3,299 spent on card XX1 at FLIPKART", "Shopping"),
    ("Rs 280 paid to Starbucks via UPI", "Food & Dining"),
]


def test_accuracy_on_handwritten_messages():
    hits = [categorize(t, "debit", "upi")[0] == want for t, want in HANDWRITTEN]
    wrong = [(t, categorize(t, "debit", "upi")[0]) for (t, _), ok in zip(HANDWRITTEN, hits) if not ok]
    assert sum(hits) / len(hits) >= 0.8, f"wrong: {wrong}"


def test_unknown_merchant_is_other_not_a_confident_guess():
    cat, conf = categorize("Rs 199 debited to VPA xyzstore123@ybl", "debit", "upi")
    assert cat == "Other" and conf < 0.45


def test_money_in_is_always_income():
    assert categorize("Rs 500 refund credited from Swiggy", "credit", "upi") == ("Income", None)
