# process_all.py
from pathlib import Path
from processing.extract_texts import TextExtractor
from processing.build_embeddings import EmbeddingBuilder
from processing.build_graph import Neo4jGraphBuilder   # правильный импорт
import os

def main():
    root_dir = Path(__file__).parent
    raw_dir = root_dir / 'data' / 'raw'
    processed_dir = root_dir / 'data' / 'processed'
    
    # 1. Извлечение текстов
    print("=== Step 1: Extract texts from raw data ===")
    extractor = TextExtractor(raw_dir, processed_dir)
    extractor.run()
    
    # 2. Построение эмбеддингов (опционально)
    print("\n=== Step 2: Build embeddings and similarity ===")
    builder = EmbeddingBuilder(processed_dir)
    builder.run()
    
    # 3. Построение графа в Neo4j с использованием исправленного класса
    print("\n=== Step 3: Build Neo4j graph ===")
    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    user = os.getenv("NEO4J_USER", "neo4j")
    password = os.getenv("NEO4J_PASSWORD", "password")
    
    graph_builder = Neo4jGraphBuilder(uri, user, password, processed_dir)
    try:
        graph_builder.run(threshold=0.5)   # threshold не используется, но метод ожидает
    finally:
        graph_builder.close()
    
    print("All processing completed!")

if __name__ == "__main__":
    main()