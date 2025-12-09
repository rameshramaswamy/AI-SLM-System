import os
import glob
from typing import List, Dict
import pypdf
from langchain_text_splitters import RecursiveCharacterTextSplitter
from .base import DataProcessor
from .sanitizer import DataSanitizer 

class PDFIngestor(DataProcessor):
    def __init__(self):
        # Optimization: Split by paragraphs first, then newlines, then sentences.
        # This keeps related concepts together.
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=1024, # Larger context for better reasoning
            chunk_overlap=100, # Overlap ensures continuity across chunks
            separators=["\n\n", "\n", ".", " ", ""]
        )
        self.sanitizer = DataSanitizer()

    def process(self, source_directory: str) -> List[Dict[str, str]]:
        dataset = []
        files = glob.glob(os.path.join(source_directory, "*.pdf"))
        print(f"   found {len(files)} PDF documents in {source_directory}")

        for file_path in files:
            raw_text = self._extract_text(file_path)
            
            # Optimization: Semantic Splitting
            chunks = self.splitter.split_text(raw_text)
            
            for chunk in chunks:
                # OPTIMIZATION 1: Deduplication
                if self.sanitizer.is_duplicate(chunk):
                    continue # Skip duplicate chunks
                
                # OPTIMIZATION 2: PII Scrubbing
                clean_chunk = self.sanitizer.clean_pii(chunk)

                dataset.append({
                    "instruction": f"Extract info from: {os.path.basename(file_path)}",
                    "input": clean_chunk, 
                    "output": " [Target Output] " + clean_chunk
                })
        
        return dataset

    def _extract_text(self, path):
        try:
            reader = pypdf.PdfReader(path)
            text = []
            for page in reader.pages:
                extracted = page.extract_text()
                if extracted:
                    text.append(extracted)
            return "\n\n".join(text) # Preserve paragraph structure
        except Exception as e:
            print(f"Error reading {path}: {e}")
            return ""

class TextIngestor(DataProcessor):
    def process(self, source_directory: str) -> List[Dict[str, str]]:
        dataset = []
        files = glob.glob(os.path.join(source_directory, "*.txt"))
        
        for file_path in files:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
                # Assuming text files are already in a structured format or just raw text
                dataset.append({
                    "instruction": "Process the following enterprise text data.",
                    "input": content[:200],
                    "output": content[200:]
                })
        return dataset