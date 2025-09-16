import re
from typing import List, Dict

class TextProcessor:
    @staticmethod
    def extract_drug_names(text: str) -> List[str]:
        """Extract potential drug names from text"""
        # Simple regex patterns for common drug mentions
        drug_patterns = [
            r'\b[A-Z][a-z]+(?:zole|mycin|cillin|phen|ol|ine|ide|ate)\b',  # Common drug suffixes
            r'\b(?:taking|prescribed|medication|drug|pill)\s+([A-Z][a-z]+)\b',  # Context-based extraction
        ]

        drugs = []
        for pattern in drug_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            drugs.extend(matches)

        return list(set(drugs))  # Remove duplicates

    @staticmethod
    def extract_dosage_info(text: str) -> List[Dict]:
        """Extract dosage information from text"""
        dosage_patterns = [
            r'(\d+)\s*(mg|g|ml|tablets?|pills?|capsules?)',
            r'(\d+)\s*times?\s*(daily|per day|a day)',
            r'(once|twice|thrice)\s*(daily|per day|a day)',
            r'every\s*(\d+)\s*(hours?|hrs?)'
        ]

        dosages = []
        for pattern in dosage_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                dosages.append({
                    'amount': match[0] if match[0].isdigit() else match[0],
                    'unit': match[1] if len(match) > 1 else '',
                    'frequency': f"{match[0]} {match[1]}" if len(match) > 1 else match[0]
                })

        return dosages

    @staticmethod
    def detect_otc_context(text: str) -> bool:
        """Detect if text mentions OTC medications"""
        otc_keywords = [
            'over the counter', 'otc', 'without prescription',
            'tylenol', 'advil', 'ibuprofen', 'acetaminophen',
            'aspirin', 'aleve', 'pharmacy', 'drug store'
        ]

        text_lower = text.lower()
        return any(keyword in text_lower for keyword in otc_keywords)
