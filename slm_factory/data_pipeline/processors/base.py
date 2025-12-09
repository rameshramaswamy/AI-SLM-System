from abc import ABC, abstractmethod
from typing import List, Dict

class DataProcessor(ABC):
    """Abstract base class for domain-specific data processors."""
    
    @abstractmethod
    def process(self, source_path: str) -> List[Dict[str, str]]:
        """
        Ingests raw data and returns a list of dictionaries in Alpaca format:
        {'instruction': '...', 'input': '...', 'output': '...'}
        """
        pass