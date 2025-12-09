import json
import random
from typing import List, Dict
from .processors.base import DataProcessor

class SyntheticDataGenerator(DataProcessor):
    def __init__(self, domain: str):
        self.domain = domain.lower()

    def process(self, source_path: str = None) -> List[Dict[str, str]]:
        """Generates synthetic domain data for MVP training."""
        data = []
        if self.domain == "accounting":
            data = self._generate_accounting()
        elif self.domain == "sales":
            data = self._generate_sales()
        elif self.domain == "marketing":
            data = self._generate_marketing()
        elif self.domain == "auditing":
            data = self._generate_audit()
        
        return data

    def _generate_accounting(self):
        prompts = [
            ("Explain the treatment of prepaid expenses under GAAP.", "", "Prepaid expenses are recorded as assets on the balance sheet and expensed over the period of benefit."),
            ("Calculate the Quick Ratio.", "Current Assets: $50k, Inventory: $10k, Current Liabilities: $20k", "Quick Ratio = (50,000 - 10,000) / 20,000 = 2.0"),
        ]
        return self._format(prompts)

    def _generate_sales(self):
        prompts = [
            ("Draft a cold email response to a hesitant client.", "Client says: 'It's too expensive.'", "Hi [Name], I understand budget is a concern. However, our solution typically has an ROI of 300% in 6 months. Would you be open to a 15-min breakdown of these numbers?"),
            ("Handle objection regarding competitor X.", "Competitor X is cheaper.", "While Competitor X has a lower sticker price, our platform includes enterprise support and security features they charge extra for."),
        ]
        return self._format(prompts)

    def _generate_marketing(self):
        prompts = [
            ("Write a tweet about our new eco-friendly packaging.", "", "Big news! 🌿 Our packaging is now 100% biodegradable. Same great product, zero waste. #Sustainability #GreenTech"),
            ("Create a blog title for SEO.", "Topic: AI in Finance", "5 Ways AI is Revolutionizing Modern Finance: A 2025 Guide"),
        ]
        return self._format(prompts)

    def _generate_audit(self):
        prompts = [
            ("Identify the risk in this process flow.", "The procurement manager approves their own purchase orders.", "CRITICAL RISK: Segregation of Duties (SoD) conflict. The approver and requester should be different individuals to prevent fraud."),
            ("What is the retention period for audit work papers?", "", "Under Sarbanes-Oxley (SOX), audit work papers must be retained for seven years."),
        ]
        return self._format(prompts)

    def _format(self, items):
        # Multiply data to simulate a larger dataset for MVP
        dataset = []
        for _ in range(25): # Duplicating for "fake" volume
            for inst, inp, out in items:
                dataset.append({
                    "instruction": inst,
                    "input": inp,
                    "output": out
                })
        return dataset