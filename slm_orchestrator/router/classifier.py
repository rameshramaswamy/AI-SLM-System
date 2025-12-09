import numpy as np
from sentence_transformers import SentenceTransformer, util
from slm_orchestrator.utils.logger import get_logger

log = get_logger("Router")

class SemanticRouter:
    def __init__(self, config):
        self.model = SentenceTransformer(config['router']['model_name'])
        self.threshold = config['router']['threshold']
        self.routes = config['router']['routes']
        
        self.route_embeddings = {}
        for domain, keywords in self.routes.items():
            self.route_embeddings[domain] = self.model.encode(keywords)

    def route(self, query: str, previous_domain: str = None) -> str:
        """
        Determines domain with Hysteresis (Sticky logic).
        If confidence is low, but we were just talking about 'Sales', stay in 'Sales'.
        """
        query_embedding = self.model.encode(query)
        best_score = -1
        best_domain = "general"

        for domain, embeddings in self.route_embeddings.items():
            scores = util.cos_sim(query_embedding, embeddings)[0]
            max_score = float(np.max(scores))
            
            if max_score > best_score:
                best_score = max_score
                best_domain = domain

        log.info("routing_decision", query=query, score=best_score, detected=best_domain, prev=previous_domain)

        # STICKY LOGIC
        if best_score < self.threshold:
            if previous_domain and previous_domain != "general":
                log.info("sticky_route_triggered", reason="ambiguous_query", fallback=previous_domain)
                return previous_domain
            return "general"
        
        return best_domain