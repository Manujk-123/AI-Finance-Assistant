"""Builds a labelled training set of realistic bank SMS (debits) for the categorizer.

Why synthetic: real bank SMS are private, so there is no public dataset to download. The templates follow the
formats Indian banks really use. Because every sample comes from a template, held-out accuracy on THIS data is
optimistic; tests/test_categorizer.py also checks hand-written messages that are not templated.
"""
import random

MERCHANTS: dict[str, list[str]] = {
    "Food & Dining": ["Swiggy", "Zomato", "Dominos", "McDonalds", "KFC", "Starbucks", "Cafe Coffee Day", "Behrouz Biryani",
                      "Haldirams", "Chaayos", "Burger King", "Pizza Hut", "Subway", "Barbeque Nation", "Raju Tea Stall",
                      "Udupi Cafe", "Third Wave Coffee", "Faasos"],
    "Groceries": ["BigBasket", "Blinkit", "Zepto", "DMart", "Reliance Fresh", "More Supermarket", "Natures Basket",
                  "Jiomart", "Licious", "Spencers", "Star Bazaar", "Instamart", "Milk Basket"],
    "Shopping": ["Amazon", "Flipkart", "Myntra", "Ajio", "Nykaa", "Decathlon", "Croma", "Lifestyle", "Meesho", "Zara",
                 "Reliance Digital", "Westside", "Pantaloons", "Ikea", "Shoppers Stop"],
    "Travel": ["Uber", "Ola Cabs", "IRCTC", "MakeMyTrip", "RedBus", "Indigo Airlines", "Rapido", "Goibibo", "Air India",
               "Namma Metro", "BMTC", "Yatra", "Cleartrip", "Ixigo", "Fastag"],
    "Bills & Utilities": ["Airtel", "Jio Prepaid", "BESCOM", "Vodafone Idea", "Tata Power", "ACT Fibernet", "BSNL",
                          "Tata Play", "Mahanagar Gas", "Water Board", "Electricity Board", "Broadband Bill", "Dish TV",
                          "Postpaid Mobile Bill", "BBPS"],
    "Entertainment": ["Netflix", "Spotify", "BookMyShow", "Hotstar", "Prime Video", "YouTube Premium", "PVR Cinemas",
                      "Inox", "Steam Games", "Sony Liv", "Zee5", "Gaana", "Playstation Store"],
    "Health": ["Apollo Pharmacy", "1mg", "PharmEasy", "Practo", "Medplus", "Netmeds", "Cult Fit", "Manipal Hospital",
               "Lenskart", "Dr Lal Pathlabs", "Fortis Hospital", "Dental Clinic", "Diagnostics Centre"],
    "Fuel": ["HP Petrol Pump", "Indian Oil", "Bharat Petroleum", "Shell Fuel", "Reliance Petrol", "Nayara Energy",
             "Essar Petrol", "BPCL Fuel Station", "IOCL Pump"],
    "EMI & Loans": ["HDFC Loan EMI", "Bajaj Finserv", "ICICI Home Loan", "SBI Car Loan", "LIC Premium", "Axis Loan EMI",
                    "Tata Capital", "Credit Card Bill", "Kotak Personal Loan", "Insurance Premium", "Education Loan EMI"],
    "Transfers": ["Rahul Sharma", "Priya Nair", "Amit Kumar", "Sneha Reddy", "Vikram Singh", "Anjali Mehta", "Karthik",
                  "Mom", "Dad", "Ravi Teja", "Divya", "Suresh Babu", "Pooja Gowda", "Landlord Rent", "Friend"],
}
CASH = "Cash Withdrawal"
CATEGORIES = sorted([*MERCHANTS, CASH])

BANKS = ["HDFC Bank", "ICICI Bank", "SBI", "Axis Bank", "Kotak Bank", "Canara Bank", "IDFC First Bank", "Yes Bank"]
HANDLES = ["okhdfcbank", "oksbi", "ybl", "paytm", "icici", "axl", "okaxis", "upi"]

UPI_T = [
    "Rs.{amt} debited from A/c XX{ac} on {d} to VPA {vpa} (UPI Ref {ref}). -{bank}",
    "Your a/c no. XXXXXX{ac} is debited for Rs {amt} on {d} and credited to {vpa}. UPI Ref No {ref}. -{bank}",
    "Sent Rs.{amt} from {bank} AC X{ac} to {vpa} on {d}. UPI Ref {ref}. Not you? Call 1800",
    "INR {amt} paid via UPI to {name} ({vpa}) on {d}. Ref {ref}. Avl bal Rs {bal}",
    "UPI txn: Rs {amt} debited A/c {ac} to {name} on {d}. Ref no {ref}",
]
CARD_T = [
    "INR {amt} spent on {bank} Card XX{ac} at {name} on {d}. Avl Lmt: Rs {bal}",
    "Rs {amt} spent using {bank} Credit Card ending {ac} at {name} on {d}. Avl limit Rs {bal}",
    "Txn of Rs.{amt} done on Card XX{ac} at {name} on {d}. Available balance Rs {bal}",
    "Purchase of INR {amt} at {name} with card ending {ac} on {d}.",
]
NET_T = [
    "Rs {amt} debited from A/c XX{ac} on {d} towards {name} via {mode}. Ref {ref}. -{bank}",
    "{mode} of Rs {amt} to {name} from A/c XX{ac} successful on {d}. Avl bal Rs {bal}",
    "Rs.{amt} paid towards {name} from {bank} A/c XX{ac} on {d}. Ref {ref}",
]
ATM_T = [
    "Dear Customer, Rs.{amt} withdrawn from ATM XX{ac} on {d}. Avl Bal Rs.{bal}. -{bank}",
    "INR {amt} cash withdrawn at ATM on {d} from A/c XX{ac}. Avl bal Rs {bal}",
    "Rs {amt} debited A/c XX{ac} on {d} - ATM cash withdrawal. Balance Rs {bal}",
]


def _vpa(name: str, rng: random.Random) -> str:
    base = name.lower().replace(" ", rng.choice([".", "", "_"]))
    return f"{base}@{rng.choice(HANDLES)}"


def _fill(tpl: str, name: str, rng: random.Random) -> str:
    amt = f"{rng.choice([rng.randint(20, 900), rng.randint(900, 25000)]):,}" + rng.choice(["", ".00", ".50"])
    d = rng.choice([f"{rng.randint(1, 28):02d}-{rng.randint(1, 12):02d}-{rng.randint(23, 26)}",
                    f"{rng.randint(1, 28):02d}/{rng.randint(1, 12):02d}/20{rng.randint(23, 26)}",
                    f"{rng.randint(1, 28):02d}-{rng.choice(['Jan', 'Feb', 'Mar', 'Apr', 'Jun', 'Aug', 'Oct'])}-{rng.randint(23, 26)}"])
    return tpl.format(
        amt=amt, ac=rng.randint(1000, 9999), d=d, name=name, vpa=_vpa(name, rng), ref=rng.randint(10**9, 10**10),
        bank=rng.choice(BANKS), bal=f"{rng.randint(500, 90000):,}.{rng.randint(0, 99):02d}",
        mode=rng.choice(["NEFT", "IMPS", "Net Banking", "RTGS"]),
    )


def generate(n_per_category: int = 140, seed: int = 7) -> list[tuple[str, str]]:
    rng = random.Random(seed)
    rows: list[tuple[str, str]] = []
    for cat, names in MERCHANTS.items():
        for _ in range(n_per_category):
            name = rng.choice(names)
            kind = rng.random()
            if cat == "Transfers":
                tpl = rng.choice(UPI_T if kind < 0.6 else NET_T)
            elif cat == "EMI & Loans":
                tpl = rng.choice(NET_T if kind < 0.6 else UPI_T)
            else:
                tpl = rng.choice(UPI_T if kind < 0.5 else CARD_T if kind < 0.85 else NET_T)
            rows.append((_fill(tpl, name, rng), cat))
    for _ in range(n_per_category):
        rows.append((_fill(rng.choice(ATM_T), "ATM", rng), CASH))
    rng.shuffle(rows)
    return rows
