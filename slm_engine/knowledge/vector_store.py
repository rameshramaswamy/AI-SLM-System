import os
from typing import List
from qdrant_client import QdrantClient, models
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sentence_transformers import SentenceTransformer
from flashrank import Ranker, RerankRequest
# NEW: Sparse Embedding for Keyword Match
from fastembed import TextEmbedding
from qdrant_client.http import models

class KnowledgeBase:
    def __init__(self, config):
        self.client = QdrantClient(url=config['engine']['qdrant_url'])
        self.embedder = SentenceTransformer(config['model']['embedding_model'])
        
        # OPTIMIZATION 2: Sparse Model for Hybrid Search (BM25-like)
        # "prithivida/splade-pp-mini-distilbert" is a fast sparse model supported by Qdrant
        self.sparse_model = TextEmbedding(model_name="prithivida/splade-pp-mini-distilbert")
        
        self.reranker = Ranker(model_name="ms-marco-TinyBERT-L-2-v2", cache_dir="./cache")
        self.splitter = RecursiveCharacterTextSplitter(chunk_size=512, chunk_overlap=50)
        self.prefix = config['engine']['collection_prefix']

    def create_collection(self, domain: str):
        collection_name = f"{self.prefix}_{domain}"
        if not self.client.collection_exists(collection_name):
            print(f"📦 Creating Hybrid Collection: {collection_name}")
            self.client.create_collection(
                collection_name=collection_name,
                vectors_config={
                    "dense": models.VectorParams(size=384, distance=models.Distance.COSINE)
                },
                # NEW: Enable Sparse Vector Index
                sparse_vectors_config={
                    "sparse": models.SparseVectorParams()
                }
            )



    def ingest_document(self, domain: str, file_path: str, content: str, access_level: str = "general"):
        collection_name = f"{self.prefix}_{domain}"
        chunks = self.splitter.create_documents([content])
        texts = [c.page_content for c in chunks]
        metadatas = [{"source": os.path.basename(file_path), "access_level": access_level} for _ in chunks]

        # 1. Generate Dense Vectors (Semantic)
        dense_embeddings = self.embedder.encode(texts).tolist()
        
        # 2. Generate Sparse Vectors (Keywords)
        # fastembed returns generators, convert to list
        sparse_embeddings = list(self.sparse_model.embed(texts)) 

        points = []
        for i, (text, dense, sparse, meta) in enumerate(zip(texts, dense_embeddings, sparse_embeddings, metadatas)):
            # Convert fastembed output to Qdrant Sparse format
            # sparse object has .indices and .values
            sparse_vector = models.SparseVector(indices=sparse.indices.tolist(), values=sparse.values.tolist())
            
            points.append(models.PointStruct(
                id=hash(text) % ((1 << 64) - 1),
                vector={
                    "dense": dense,
                    "sparse": sparse_vector
                },
                payload={"text": text, **meta}
            ))

        self.client.upsert(collection_name=collection_name, points=points)
        print(f"   ✅ Indexed {len(points)} Hybrid Vectors (Dense + Sparse)")

    def init_cache(self):
        """Creates a cache collection if not exists."""
        if not self.client.collection_exists("semantic_cache"):
            self.client.create_collection(
                collection_name="semantic_cache",
                vectors_config=models.VectorParams(size=384, distance=models.Distance.COSINE)
            )
            
    def check_cache(self, query: str, threshold: float = 0.98) -> str:
        """Returns cached answer if query is semantically identical."""
        query_vector = self.embedder.encode(query).tolist()
        hits = self.client.search(
            collection_name="semantic_cache",
            query_vector=query_vector,
            limit=1
        )
        if hits and hits[0].score > threshold:
            return hits[0].payload['answer']
        return None
    
    def add_to_cache(self, query: str, answer: str):
        """Saves Query+Answer pair."""
        vector = self.embedder.encode(query).tolist()
        self.client.upsert(
            collection_name="semantic_cache",
            points=[models.PointStruct(
                id=hash(query) % ((1 << 64) - 1),
                vector=vector,
                payload={"query": query, "answer": answer}
            )]
        )

    def search(self, domain: str, query: str, user_role: str = "employee", limit: int = 5) -> List[str]:
        collection_name = f"{self.prefix}_{domain}"

        security_filter = None
        if user_role != "admin":
            # Define role hierarchy or allowed tags
            allowed_levels = ["general"]
            if user_role == "manager":
                allowed_levels.append("manager")
            
            security_filter = models.Filter(
                must=[
                    models.FieldCondition(
                        key="access_level",
                        match=models.MatchAny(any=allowed_levels)
                    )
                ]
            )
                    
        # 1. Encode Query for both modes
        dense_query = self.embedder.encode(query).tolist()
        sparse_query_gen = list(self.sparse_model.embed([query]))[0]
        sparse_query = models.SparseVector(
            indices=sparse_query_gen.indices.tolist(), 
            values=sparse_query_gen.values.tolist()
        )

        # 2. Hybrid Search (Fusion)
        # Prefetch improves performance by gathering candidates from both indices
        try:
            hits = self.client.query_points(
                collection_name=collection_name,
                prefetch=[
                    models.Prefetch(query=dense_query, using="dense", limit=limit*2),
                    models.Prefetch(query=sparse_query, using="sparse", limit=limit*2),
                ],
                query=models.FusionQuery(method=models.Fusion.RRF), # Reciprocal Rank Fusion
                limit=limit * 2
            ).points
        except Exception as e:
            print(f"Search Error: {e}")
            return []

        if not hits: return []

        # 3. Rerank (The Final Polish)
        passages = [{"id": h.id, "text": h.payload['text'], "meta": h.payload} for h in hits]
        rerank_request = RerankRequest(query=query, passages=passages)
        results = self.reranker.rank(rerank_request)
        
        return [res['text'] for res in results[:limit] if res['score'] > 0.4]