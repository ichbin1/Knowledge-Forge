# processing/build_embeddings.py
import numpy as np
import pandas as pd
from pathlib import Path
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
from tqdm import tqdm
import pickle

class EmbeddingBuilder:
    def __init__(self, processed_dir: Path, model_name='intfloat/multilingual-e5-large', use_gpu=False):
        self.processed_dir = Path(processed_dir)
        self.model_name = model_name
        self.device = 'cuda' if use_gpu else 'cpu'
        self.model = SentenceTransformer(model_name, device=self.device)
        
    def load_texts(self, filename='all_texts.csv'):
        file_path = self.processed_dir / filename
        if not file_path.exists():
            raise FileNotFoundError(f"{file_path} not found. Run extract_texts.py first.")
        df = pd.read_csv(file_path, encoding='utf-8')
        # Объединяем заголовок и содержимое для лучшего представления
        texts = [f"{row['title']}\n{row['content']}" for _, row in df.iterrows()]
        return df, texts
    
    def compute_embeddings(self, texts, batch_size=32):
        print(f"Computing embeddings for {len(texts)} texts using {self.model_name}...")
        embeddings = self.model.encode(
            texts, 
            batch_size=batch_size,
            show_progress_bar=True,
            normalize_embeddings=True  # для косинусной близости
        )
        return embeddings
    
    def compute_similarity_matrix(self, embeddings):
        print("Computing cosine similarity matrix...")
        similarity = cosine_similarity(embeddings)
        return similarity
    
    def save_results(self, df, embeddings, similarity, prefix=''):
        # Сохраняем эмбеддинги
        emb_path = self.processed_dir / f"{prefix}embeddings.npy"
        np.save(emb_path, embeddings)
        print(f"Embeddings saved to {emb_path}")
        
        # Сохраняем матрицу схожести
        sim_path = self.processed_dir / f"{prefix}similarity.npy"
        np.save(sim_path, similarity)
        print(f"Similarity matrix saved to {sim_path}")
        
        # Сохраняем метаданные (тексты и индексы)
        df.to_csv(self.processed_dir / f"{prefix}metadata.csv", index=False)
        
    def run(self, filename='all_texts.csv', prefix=''):
        df, texts = self.load_texts(filename)
        embeddings = self.compute_embeddings(texts)
        similarity = self.compute_similarity_matrix(embeddings)
        self.save_results(df, embeddings, similarity, prefix)

if __name__ == "__main__":
    root_dir = Path(__file__).parent.parent
    processed_dir = root_dir / 'data' / 'processed'
    builder = EmbeddingBuilder(processed_dir)
    builder.run()
    