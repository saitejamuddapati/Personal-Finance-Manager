"""
AI Personal Finance Manager - Data Normalizer

Normalizes financial transactions, merchants, UPI rails, and CSV safety.
"""

import re
from datetime import datetime, date
from typing import Optional, Dict, Any, List, Tuple
from decimal import Decimal, ROUND_HALF_UP


class DataNormalizer:
    """Normalizes financial transaction data"""

    MERCHANT_MAPPINGS = {
        # Global / E-Commerce
        'amzn': 'Amazon',
        'amazon': 'Amazon',
        'amzn mktp': 'Amazon',
        'amazon marketplace': 'Amazon',
        'amazon.com': 'Amazon',
        'amazon.in': 'Amazon',
        'amazon prime': 'Amazon Prime',
        'flipkart': 'Flipkart',
        'myntra': 'Myntra',
        'nykaa': 'Nykaa',
        'ajio': 'Ajio',
        'meesho': 'Meesho',
        'apple store': 'Apple',
        'apple': 'Apple',
        # Food & Quick Commerce
        'swiggy': 'Swiggy',
        'zomato': 'Zomato',
        'blinkit': 'Blinkit',
        'zepto': 'Zepto',
        'bigbasket': 'BigBasket',
        'instamart': 'Swiggy Instamart',
        'uber eats': 'Uber Eats',
        'ubereats': 'Uber Eats',
        'doordash': 'DoorDash',
        'grubhub': 'Grubhub',
        'starbucks': 'Starbucks',
        'dunkin': "Dunkin'",
        'mcdonald': "McDonald's",
        'mcdonalds': "McDonald's",
        'burger king': 'Burger King',
        'kfc': 'KFC',
        'domino': "Domino's",
        'dominos': "Domino's",
        'pizza hut': 'Pizza Hut',
        'subway': 'Subway',
        'chipotle': 'Chipotle',
        # Transport & Travel
        'uber': 'Uber',
        'ola': 'Ola',
        'rapido': 'Rapido',
        'lyft': 'Lyft',
        'irctc': 'IRCTC',
        'makemytrip': 'MakeMyTrip',
        'goibibo': 'Goibibo',
        'indigo': 'IndiGo',
        'air india': 'Air India',
        'airbnb': 'Airbnb',
        'booking.com': 'Booking.com',
        # Streaming & Digital Subscriptions
        'netflix': 'Netflix',
        'spotify': 'Spotify',
        'hotstar': 'Disney+ Hotstar',
        'jiocinema': 'JioCinema',
        'sonyliv': 'SonyLIV',
        'zee5': 'ZEE5',
        'youtube premium': 'YouTube Premium',
        'disney+': 'Disney+',
        'hulu': 'Hulu',
        'hbo max': 'HBO Max',
        'openai': 'OpenAI',
        'chatgpt': 'ChatGPT',
        'anthropic': 'Claude',
        'claude': 'Claude',
        'github': 'GitHub',
        'notion': 'Notion',
        'canva': 'Canva',
        'adobe': 'Adobe',
        'microsoft': 'Microsoft',
        'google one': 'Google One',
        # Telecom & Utilities
        'jio': 'Jio',
        'airtel': 'Airtel',
        'vodafone': 'Vi',
        'bsnl': 'BSNL',
        'bescom': 'BESCOM',
        'tata power': 'Tata Power',
        'adani electricity': 'Adani Electricity',
        # Investments & Fintech
        'zerodha': 'Zerodha',
        'groww': 'Groww',
        'upstox': 'Upstox',
        'cred': 'CRED',
        'phonepe': 'PhonePe',
        'google pay': 'Google Pay',
        'gpay': 'Google Pay',
        'paytm': 'Paytm',
        'razorpay': 'Razorpay',
        # Retail & Pharmacies
        'walmart': 'Walmart',
        'target': 'Target',
        'costco': 'Costco',
        'dmart': 'DMart',
        'reliance retail': 'Reliance Retail',
        'apollo pharmacy': 'Apollo Pharmacy',
        'pharmeasy': 'PharmEasy',
        '1mg': 'Tata 1mg',
        'cult.fit': 'Cult.fit',
        'cultfit': 'Cult.fit',
    }

    DEFAULT_CATEGORIES = [
        'Food & Dining',
        'Groceries',
        'Shopping',
        'Housing',
        'Transportation',
        'Travel',
        'Bills & Utilities',
        'Subscriptions',
        'Entertainment',
        'Health & Fitness',
        'Education',
        'Investments',
        'Income',
        'Transfer',
        'Other',
    ]

    CATEGORY_KEYWORDS = {
        'Food & Dining': [
            'restaurant', 'cafe', 'coffee', 'food', 'dining', 'lunch', 'dinner',
            'breakfast', 'bakery', 'pizza', 'sushi', 'grill', 'kitchen', 'eats',
            'mcdonald', 'starbucks', 'chipotle', 'subway', 'doordash', 'grubhub',
            'swiggy', 'zomato', 'domino', 'kfc', 'biryani', 'chai', 'tea',
        ],
        'Groceries': [
            'grocery', 'supermarket', 'blinkit', 'zepto', 'bigbasket', 'instamart',
            'dmart', 'whole foods', 'trader joe', 'aldi', 'kroger', 'safeway', 'milk', 'vegetables',
        ],
        'Housing': [
            'rent', 'landlord', 'maintenance', 'society', 'housing', 'mortgage', 'lease',
        ],
        'Shopping': [
            'retail', 'store', 'shop', 'market', 'mall', 'outlet', 'amazon',
            'flipkart', 'myntra', 'nykaa', 'ajio', 'meesho', 'walmart', 'target',
            'costco', 'best buy', 'clothing', 'fashion', 'apple store', 'boutique', 'watch',
        ],
        'Transportation': [
            'gas', 'fuel', 'petrol', 'diesel', 'uber', 'ola', 'rapido', 'lyft',
            'taxi', 'auto', 'cab', 'parking', 'toll', 'fastag', 'metro', 'bus',
            'train', 'car repair', 'service station', 'shell', 'hpcl', 'bpcl', 'iocl',
        ],
        'Travel': [
            'airline', 'flight', 'hotel', 'lodging', 'airbnb', 'booking',
            'expedia', 'makemytrip', 'goibibo', 'irctc', 'indigo', 'travel', 'vacation', 'trip',
        ],
        'Bills & Utilities': [
            'electric', 'electricity', 'water', 'sewer', 'trash', 'internet',
            'broadband', 'wifi', 'phone', 'mobile', 'recharge', 'bill', 'utility',
            'jio', 'airtel', 'bescom', 'tata power', 'comcast', 'at&t', 'gas bill',
        ],
        'Subscriptions': [
            'subscription', 'membership', 'netflix', 'spotify', 'hulu', 'disney',
            'hotstar', 'jiocinema', 'sonyliv', 'zee5', 'hbo', 'prime', 'youtube premium',
            'chatgpt', 'openai', 'claude', 'github', 'notion', 'icloud', 'google one', 'monthly', 'recurring',
        ],
        'Entertainment': [
            'movie', 'theater', 'cinema', 'pvr', 'inox', 'bookmyshow', 'concert',
            'event', 'game', 'gaming', 'ticket', 'entertainment', 'fun',
        ],
        'Health & Fitness': [
            'gym', 'fitness', 'cult.fit', 'cultfit', 'pharmacy', 'medical', 'doctor',
            'hospital', 'clinic', 'apollo', 'pharmeasy', '1mg', 'health', 'dental',
            'vision', 'insurance', 'cvs', 'walgreens', 'planet fitness',
        ],
        'Education': [
            'school', 'university', 'college', 'course', 'tuition', 'book',
            'udemy', 'coursera', 'education', 'learning', 'training', 'student',
        ],
        'Investments': [
            'zerodha', 'groww', 'upstox', 'mutual fund', 'sip', 'nps', 'ppf',
            'stocks', 'equity', 'investment', 'dividend', '401k', 'ira',
        ],
        'Income': [
            'salary', 'payroll', 'wage', 'income', 'refund', 'reimbursement',
            'cashback', 'stipend', 'freelance', 'bonus', 'direct deposit',
        ],
        'Transfer': [
            'transfer', 'wire', 'ach', 'zelle', 'venmo', 'neft', 'imps', 'rtgs',
            'self transfer', 'p2p', 'wallet load',
        ],
    }

    CURRENCY_SYMBOLS = {
        'INR': '₹',
        'USD': '$',
        'EUR': '€',
        'GBP': '£',
        'JPY': '¥',
    }

    @classmethod
    def get_currency_symbol(cls, currency: str = "INR") -> str:
        return cls.CURRENCY_SYMBOLS.get((currency or "INR").upper(), currency or "₹")

    @classmethod
    def sanitize_csv_cell(cls, value: Any) -> str:
        """Neutralize CSV/Excel formula injection (=, +, -, @, tab, CR)."""
        s = "" if value is None else str(value)
        if s and s[0] in ('=', '+', '-', '@', '\t', '\r'):
            return "'" + s
        return s

    @classmethod
    def normalize_date(cls, date_val: Any, formats: Optional[List[str]] = None) -> Optional[date]:
        if isinstance(date_val, date) and not isinstance(date_val, datetime):
            return date_val
        if isinstance(date_val, datetime):
            return date_val.date()
        if date_val is None or (isinstance(date_val, float) and str(date_val) == 'nan'):
            return None

        date_str = str(date_val).strip()
        if not date_str or date_str.lower() in ('nan', 'nat', 'none', 'null'):
            return None

        if formats is None:
            formats = [
                '%Y-%m-%d',
                '%Y-%m-%dT%H:%M:%S',
                '%m/%d/%Y',
                '%d/%m/%Y',
                '%m-%d-%Y',
                '%d-%m-%Y',
                '%Y/%m/%d',
                '%m/%d/%y',
                '%d/%m/%y',
                '%b %d, %Y',
                '%B %d, %Y',
                '%d %b %Y',
                '%d %B %Y',
            ]

        for fmt in formats:
            try:
                return datetime.strptime(date_str[:19] if 'T' in fmt else date_str, fmt).date()
            except ValueError:
                continue

        try:
            from dateutil import parser
            return parser.parse(date_str, dayfirst=True).date()
        except Exception:
            return None

    @classmethod
    def normalize_amount(cls, amount: Any) -> float:
        if amount is None:
            return 0.0
        if isinstance(amount, (int, float)):
            if str(amount) == 'nan':
                return 0.0
            return float(amount)

        amount_str = str(amount).strip()
        if not amount_str or amount_str.lower() in ('nan', 'none', 'null', '-'):
            return 0.0

        amount_str = re.sub(r'[₹$€£¥,]', '', amount_str)
        amount_str = re.sub(r'^(rs\.?|inr)\s*', '', amount_str, flags=re.IGNORECASE)

        if amount_str.startswith('(') and amount_str.endswith(')'):
            amount_str = '-' + amount_str[1:-1]

        upper = amount_str.upper()
        if upper.endswith(' CR'):
            amount_str = amount_str[:-3].strip()
        elif upper.endswith(' DR'):
            amount_str = '-' + amount_str[:-3].strip()

        try:
            return float(amount_str)
        except ValueError:
            return 0.0

    @classmethod
    def normalize_description(cls, description: str) -> str:
        if not description:
            return ""
        desc = str(description).strip()
        desc = ' '.join(desc.split())
        desc = re.sub(r'\s*\*+\s*', ' ', desc)
        desc = re.sub(r'\s{2,}', ' ', desc)
        return desc.strip()

    @classmethod
    def extract_upi_vpa(cls, text: str) -> Optional[str]:
        if not text:
            return None
        match = re.search(r'\b([a-zA-Z0-9._-]{2,}@[a-zA-Z0-9]{2,})\b', text)
        if match:
            candidate = match.group(1).lower()
            # Filter out standard email domains if clearly an email vs UPI handle
            if not candidate.endswith(('.com', '.in', '.org', '.net')):
                return candidate
        return None

    @classmethod
    def extract_payment_rail(cls, description: str) -> str:
        if not description:
            return "OTHER"
        d = description.lower()
        if any(k in d for k in ('upi', 'gpay', 'google pay', 'phonepe', 'paytm', 'bhim', '@ok', '@ybl', '@ibl', '@axl', '@paytm')):
            return "UPI"
        if 'imps' in d:
            return "IMPS"
        if 'neft' in d:
            return "NEFT"
        if 'rtgs' in d:
            return "RTGS"
        if any(k in d for k in ('card', 'pos ', 'visa', 'mastercard', 'rupay', 'debit card', 'credit card')):
            return "CARD"
        if 'atm' in d or 'cash' in d:
            return "CASH"
        if any(k in d for k in ('netbanking', 'ach', 'wire')):
            return "NETBANKING"
        return "OTHER"

    @classmethod
    def extract_merchant(cls, description: str) -> str:
        if not description:
            return ""
        desc_lower = cls.normalize_description(description).lower()
        for pattern, merchant in cls.MERCHANT_MAPPINGS.items():
            if re.search(rf'(?:^|[\s/\-_@]){re.escape(pattern)}(?:$|[\s/\-_@.,])', desc_lower) or (
                len(pattern) >= 5 and pattern in desc_lower
            ):
                return merchant

        # Strip common UPI prefixes like UPI/DR/123456/MERCHANT/...
        upi_parts = [p.strip() for p in re.split(r'[|/]', desc_lower) if p.strip()]
        if upi_parts and upi_parts[0] in ('upi', 'imps', 'neft', 'pos'):
            for part in upi_parts[1:]:
                if not part.isdigit() and part not in ('dr', 'cr', 'p2m', 'p2p') and '@' not in part and len(part) >= 3:
                    return ' '.join(w.capitalize() for w in part.split()[:3])

        cleaned = re.sub(r'\s+\d+.*$', '', desc_lower)
        cleaned = re.sub(r'\s+[a-z]{2}\s*$', '', cleaned)
        cleaned = re.sub(r'\s+#.*$', '', cleaned)
        words = [w for w in cleaned.split() if len(w) > 1]
        capitalized = [w.capitalize() for w in words[:3]]
        return ' '.join(capitalized) if capitalized else description[:30]

    @classmethod
    def categorize_transaction(
        cls,
        description: str,
        amount: float = 0,
        transaction_type: Optional[str] = None,
    ) -> str:
        if not description:
            return 'Other'

        desc_lower = cls.normalize_description(description).lower()

        if transaction_type == 'credit':
            if any(kw in desc_lower for kw in cls.CATEGORY_KEYWORDS['Income']):
                return 'Income'
            if any(kw in desc_lower for kw in cls.CATEGORY_KEYWORDS['Transfer']):
                return 'Transfer'
            return 'Income'

        if amount < 0 or any(kw in desc_lower for kw in ('salary', 'payroll', 'direct deposit', 'stipend')):
            return 'Income'

        for category, keywords in cls.CATEGORY_KEYWORDS.items():
            if category in ('Income', 'Other'):
                continue
            for keyword in keywords:
                if keyword in desc_lower:
                    return category

        return 'Other'

    @classmethod
    def parse_natural_language_transaction(cls, text: str) -> Dict[str, Any]:
        """
        Parse quick natural-language expense/income input like:
        'zomato 450 upi', 'salary 85000 credit', 'uber airport 620 yesterday'
        """
        raw = cls.normalize_description(text)
        lower = raw.lower()

        # Extract amount
        amt_match = re.search(r'(?:₹|rs\.?|inr|\$)?\s*([\d,]+(?:\.\d{1,2})?)', lower)
        amount = float(amt_match.group(1).replace(',', '')) if amt_match else 0.0

        tx_type = 'debit'
        if any(w in lower for w in ('salary', 'income', 'received', 'credit', 'credited', 'refund', 'dividend', 'bonus')):
            tx_type = 'credit'

        tx_date = date.today()
        if 'yesterday' in lower:
            from datetime import timedelta
            tx_date = date.today() - timedelta(days=1)

        # Clean description by removing bare command keywords
        cleaned_desc = re.sub(r'\b(yesterday|today|spent|paid|received|credit|debit)\b', '', raw, flags=re.IGNORECASE)
        cleaned_desc = re.sub(r'(?:₹|rs\.?|inr|\$)?\s*[\d,]+(?:\.\d{1,2})?', '', cleaned_desc, count=1).strip()
        if not cleaned_desc:
            cleaned_desc = raw

        merchant = cls.extract_merchant(cleaned_desc)
        payment_rail = cls.extract_payment_rail(raw)
        upi_vpa = cls.extract_upi_vpa(raw)
        category = cls.categorize_transaction(cleaned_desc, amount, tx_type)

        return {
            'description': cleaned_desc or merchant or raw,
            'amount': round(amount, 2),
            'transaction_type': tx_type,
            'date': tx_date,
            'category': category,
            'merchant': merchant,
            'payment_rail': payment_rail,
            'upi_vpa': upi_vpa,
        }

    @classmethod
    def normalize_currency(cls, currency: str) -> str:
        if not currency:
            return 'INR'
        currency_clean = currency.strip().upper()
        currency_map = {
            '$': 'USD', '€': 'EUR', '£': 'GBP', '¥': 'JPY', '₹': 'INR',
            'RS': 'INR', 'RS.': 'INR', 'INDIAN RUPEE': 'INR', 'US DOLLAR': 'USD',
        }
        return currency_map.get(currency_clean, currency_clean[:3])

    @classmethod
    def round_amount(cls, amount: float, decimal_places: int = 2) -> float:
        d = Decimal(str(amount))
        quantum = Decimal('10') ** (-decimal_places)
        return float(d.quantize(quantum, rounding=ROUND_HALF_UP))
