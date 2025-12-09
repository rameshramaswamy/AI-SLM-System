import numpy as np
from scipy.stats import ks_2samp
from sentence_transformers import SentenceTransformer

class DriftDetector:
    def __init__(self, reference_data_path=None):
        self.model = SentenceTransformer('all-MiniLM-L6-v2')
        # In prod, load baseline embeddings from a Feature Store (e.g., Feast)
        # For now, we simulate a baseline distribution (mean=0, std=1)
        self.baseline_dist = np.random.normal(0, 1, 1000) 

    def check_drift(self, new_texts: list) -> bool:
        """
        Returns True if drift is detected (Statistical difference > threshold).
        """
        if not new_texts:
            return False

        print("   🔍 Calculating Embeddings for Drift Check...")
        embeddings = self.model.encode(new_texts)
        
        # Reduce dimensionality to 1D for KS-Test (e.g., using magnitude/norm)
        new_dist = np.linalg.norm(embeddings, axis=1)
        
        # Perform KS Test
        statistic, p_value = ks_2samp(self.baseline_dist, new_dist)
        
        # Interpretation: Low p-value (<0.05) means distributions are different
        is_drifted = p_value < 0.05
        
        if is_drifted:
            print(f"   ⚠️  DRIFT DETECTED! (p-value: {p_value:.5f}). Data distribution has changed.")
        else:
            print(f"   ✅ Data Stability Confirmed (p-value: {p_value:.5f}).")
            
        return is_drifted