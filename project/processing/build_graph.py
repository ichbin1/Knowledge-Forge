# processing/build_graph.py
#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Модуль построения графа знаний для платформы саморазвития.
Извлекает ключевые понятия из текстов, строит граф совместной встречаемости,
кластеризует понятия и загружает результат в Neo4j, а также сохраняет JSON для D3.js.

Исправления:
- Гарантируется уникальность связей (одно ребро между двумя узлами)
- Очистка старых данных перед загрузкой нового графа
- Лемматизация и фильтрация шумов
- Сохранение координат (x, y) в Neo4j
"""

import os
import re
import json
from collections import Counter
from typing import List, Tuple, Optional
from pathlib import Path

import pandas as pd
import numpy as np
from dotenv import load_dotenv
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.cluster import SpectralClustering
from neo4j import GraphDatabase
import networkx as nx
import pymorphy2
from nltk.corpus import stopwords

load_dotenv()

try:
    STOP_WORDS = set(stopwords.words('russian'))
except LookupError:
    import nltk
    nltk.download('stopwords')
    STOP_WORDS = set(stopwords.words('russian'))

EXTRA_STOP_WORDS = {
    'это', 'так', 'все', 'как', 'его', 'ее', 'их', 'быть', 'для',
    'который', 'также', 'более', 'очень', 'можно', 'нужно', 'должен',
    'например', 'таким', 'образом', 'следовательно', 'итак', 'вот',
    'является', 'находится', 'имеет', 'может', 'будет', 'после', 'перед'
}


class Neo4jGraphBuilder:
    """
    Построитель графа знаний с загрузкой в Neo4j.
    Совместим с интерфейсом из process_all.py.
    """

    def __init__(self, uri: str, user: str, password: str, processed_dir: Path):
        """
        Args:
            uri: Neo4j URI (bolt://...)
            user: логин
            password: пароль
            processed_dir: путь к директории data/processed (где лежит metadata.csv)
        """
        self.neo4j_uri = uri
        self.neo4j_user = user
        self.neo4j_password = password
        self.processed_dir = Path(processed_dir)
        self.driver = None

        self.morph = pymorphy2.MorphAnalyzer()
        self.stop_words = STOP_WORDS.union(EXTRA_STOP_WORDS)

        # Внутренние данные
        self.documents = None
        self.concepts_per_doc = None
        self.global_concepts = None
        self.adjacency_matrix = None
        self.cluster_labels = None

    def _load_texts(self) -> pd.DataFrame:
        """Загружает тексты из metadata.csv."""
        csv_path = self.processed_dir / "metadata.csv"
        if not csv_path.exists():
            raise FileNotFoundError(f"CSV файл не найден: {csv_path}")
        df = pd.read_csv(csv_path)
        required_cols = {'title', 'content', 'source'}
        if not required_cols.issubset(df.columns):
            raise ValueError(f"CSV должен содержать колонки: {required_cols}")
        df = df[df['content'].notna() & (df['content'].str.strip() != '')]
        print(f"Загружено {len(df)} документов")
        self.documents = df['content'].tolist()
        return df

    def _preprocess_text(self, text: str) -> str:
        """Лемматизация и очистка текста."""
        text = text.lower()
        text = re.sub(r'[^\w\s]', ' ', text)
        tokens = text.split()
        lemmas = []
        for token in tokens:
            if len(token) < 3 or token in self.stop_words:
                continue
            if token.isdigit():
                continue
            lemma = self.morph.parse(token)[0].normal_form
            if lemma not in self.stop_words and len(lemma) >= 3:
                lemmas.append(lemma)
        return ' '.join(lemmas)

    def _extract_concepts(self, top_n: int = 15, max_df: float = 0.8, min_df: int = 2) -> List[List[str]]:
        """Извлечение ключевых понятий TF-IDF."""
        if self.documents is None:
            raise ValueError("Сначала загрузите тексты")
        print("Предобработка текстов...")
        preprocessed = [self._preprocess_text(doc) for doc in self.documents]
        print("Вычисление TF-IDF...")
        vectorizer = TfidfVectorizer(
            token_pattern=r'(?u)\b\w+\b',
            max_df=max_df,
            min_df=min_df,
            ngram_range=(1, 2)
        )
        tfidf_matrix = vectorizer.fit_transform(preprocessed)
        feature_names = vectorizer.get_feature_names_out()
        concepts_per_doc = []
        for row in tfidf_matrix:
            if row.nnz == 0:
                concepts_per_doc.append([])
                continue
            row_dense = row.toarray().flatten()
            top_indices = row_dense.argsort()[-top_n:][::-1]
            doc_concepts = [feature_names[idx] for idx in top_indices if row_dense[idx] > 0]
            concepts_per_doc.append(doc_concepts)
        total_unique = set(c for doc in concepts_per_doc for c in doc)
        print(f"Извлечено уникальных понятий (до фильтрации): {len(total_unique)}")
        self.concepts_per_doc = concepts_per_doc
        return concepts_per_doc

    def _build_cooccurrence_graph(self, concepts_per_doc: List[List[str]]) -> Tuple[np.ndarray, List[str]]:
        """Строит матрицу совместной встречаемости."""
        concept_set = set()
        for concepts in concepts_per_doc:
            concept_set.update(concepts)
        global_concepts = sorted(concept_set)
        n = len(global_concepts)
        concept_to_idx = {c: i for i, c in enumerate(global_concepts)}
        adj = np.zeros((n, n), dtype=int)
        for concepts in concepts_per_doc:
            unique_concepts = list(set(concepts))
            m = len(unique_concepts)
            for i in range(m):
                for j in range(i + 1, m):
                    idx_i = concept_to_idx[unique_concepts[i]]
                    idx_j = concept_to_idx[unique_concepts[j]]
                    adj[idx_i, idx_j] += 1
                    adj[idx_j, idx_i] += 1

        # Удаляем слишком частые понятия (>80% документов)
        total_docs = len(concepts_per_doc)
        doc_freq = np.zeros(n)
        for doc_concepts in concepts_per_doc:
            unique_in_doc = set(doc_concepts)
            for concept in unique_in_doc:
                doc_freq[concept_to_idx[concept]] += 1
        high_freq_threshold = 0.8 * total_docs
        keep = doc_freq <= high_freq_threshold
        keep_indices = np.where(keep)[0]
        if len(keep_indices) < n:
            print(f"Удалено {n - len(keep_indices)} слишком общих понятий")
            adj = adj[np.ix_(keep_indices, keep_indices)]
            global_concepts = [global_concepts[i] for i in keep_indices]

        # Удаляем изолированные узлы
        degrees = np.sum(adj, axis=0)
        isolated = np.where(degrees == 0)[0]
        if len(isolated) > 0:
            keep2 = np.where(degrees > 0)[0]
            print(f"Удалено {len(isolated)} изолированных понятий")
            adj = adj[np.ix_(keep2, keep2)]
            global_concepts = [global_concepts[i] for i in keep2]

        print(f"Итоговое количество понятий: {len(global_concepts)}")
        self.global_concepts = global_concepts
        self.adjacency_matrix = adj
        return adj, global_concepts

    def _cluster_concepts(self, adjacency_matrix: np.ndarray, n_clusters: int = 5) -> np.ndarray:
        """Спектральная кластеризация."""
        n_nodes = adjacency_matrix.shape[0]
        if n_clusters > n_nodes:
            n_clusters = max(2, n_nodes // 2)
            print(f"Уменьшено число кластеров до {n_clusters}")
        clustering = SpectralClustering(
            n_clusters=n_clusters,
            affinity='precomputed',
            random_state=42,
            assign_labels='discretize'
        )
        labels = clustering.fit_predict(adjacency_matrix)
        self.cluster_labels = labels
        cluster_counts = Counter(labels)
        print("Распределение по кластерам:")
        for cid, cnt in sorted(cluster_counts.items()):
            print(f"  Кластер {cid}: {cnt} понятий")
        return labels

    def _clear_neo4j_graph(self):
        """Удаляет все узлы Concept и связи."""
        with self.driver.session() as session:
            session.run("MATCH (c:Concept) DETACH DELETE c")
            print("Старый граф полностью удалён из Neo4j")

    def _save_to_neo4j(self, concepts: List[str], adjacency_matrix: np.ndarray,
                       min_weight: int = 1, save_positions: bool = True, clear_first: bool = True):
        """Сохраняет узлы и связи в Neo4j."""
        if self.cluster_labels is None:
            raise ValueError("Сначала выполните кластеризацию")
        self.driver = GraphDatabase.driver(self.neo4j_uri,
                                           auth=(self.neo4j_user, self.neo4j_password))
        if clear_first:
            self._clear_neo4j_graph()

        with self.driver.session() as session:
            session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (c:Concept) REQUIRE c.name IS UNIQUE")
            session.run("CREATE INDEX IF NOT EXISTS FOR (c:Concept) ON (c.cluster)")
            if save_positions:
                session.run("CREATE INDEX IF NOT EXISTS FOR (c:Concept) ON (c.x, c.y)")

            print("Создание узлов в Neo4j...")
            for idx, concept in enumerate(concepts):
                cluster_id = int(self.cluster_labels[idx])
                session.run(
                    "MERGE (c:Concept {name: $name}) "
                    "ON CREATE SET c.cluster = $cluster "
                    "ON MATCH SET c.cluster = $cluster",
                    name=concept, cluster=cluster_id
                )

            print("Создание связей в Neo4j...")
            n = len(concepts)
            total_rels = 0
            for i in range(n):
                for j in range(i + 1, n):
                    weight = int(adjacency_matrix[i, j])
                    if weight >= min_weight:
                        session.run(
                            "MATCH (a:Concept {name: $name1}) "
                            "MATCH (b:Concept {name: $name2}) "
                            "MERGE (a)-[r:CO_OCCURS_WITH]-(b) "
                            "ON CREATE SET r.weight = $weight "
                            "ON MATCH SET r.weight = $weight",
                            name1=concepts[i], name2=concepts[j], weight=weight
                        )
                        total_rels += 1
            print(f"Создано {total_rels} связей (weight >= {min_weight})")

            if save_positions:
                self._save_positions_to_neo4j(concepts)

    def _save_positions_to_neo4j(self, concepts: List[str]):
        """Вычисляет и сохраняет координаты узлов."""
        print("Вычисление координат для узлов графа...")
        G = nx.Graph()
        for i, concept in enumerate(concepts):
            G.add_node(i, name=concept)
        n = len(concepts)
        for i in range(n):
            for j in range(i + 1, n):
                weight = int(self.adjacency_matrix[i, j])
                if weight > 0:
                    G.add_edge(i, j, weight=weight)
        pos = nx.spring_layout(G, seed=42, k=2, iterations=50)
        xs = [p[0] for p in pos.values()]
        ys = [p[1] for p in pos.values()]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)

        def norm_x(x): return (x - min_x) / (max_x - min_x) * 800 if max_x > min_x else 400
        def norm_y(y): return (y - min_y) / (max_y - min_y) * 600 if max_y > min_y else 300

        with self.driver.session() as session:
            for idx, concept in enumerate(concepts):
                x = norm_x(pos[idx][0])
                y = norm_y(pos[idx][1])
                session.run(
                    "MATCH (c:Concept {name: $name}) SET c.x = $x, c.y = $y",
                    name=concept, x=x, y=y
                )
        print(f"Сохранены координаты для {len(concepts)} узлов")

    def _save_to_json(self, concepts: List[str], adjacency_matrix: np.ndarray):
        """Сохраняет JSON для фронтенда."""
        G = nx.Graph()
        for i, concept in enumerate(concepts):
            G.add_node(i, name=concept, cluster=int(self.cluster_labels[i]))
        n = len(concepts)
        for i in range(n):
            for j in range(i + 1, n):
                weight = int(adjacency_matrix[i, j])
                if weight > 0:
                    G.add_edge(i, j, weight=weight)
        pos = nx.spring_layout(G, seed=42, k=2, iterations=50)
        nodes_json = []
        for i, concept in enumerate(concepts):
            nodes_json.append({
                "id": i,
                "name": concept,
                "cluster": int(self.cluster_labels[i]),
                "x": float(pos[i][0]),
                "y": float(pos[i][1])
            })
        links_json = []
        for i, j, data in G.edges(data=True):
            links_json.append({
                "source": i,
                "target": j,
                "weight": data["weight"]
            })
        out_nodes = self.processed_dir / "graph_nodes.json"
        out_links = self.processed_dir / "graph_links.json"
        with open(out_nodes, 'w', encoding='utf-8') as f:
            json.dump(nodes_json, f, ensure_ascii=False, indent=2)
        with open(out_links, 'w', encoding='utf-8') as f:
            json.dump(links_json, f, ensure_ascii=False, indent=2)
        print(f"JSON сохранён: {out_nodes} ({len(nodes_json)} узлов), {out_links} ({len(links_json)} связей)")

    def run(self, threshold: float = 0.5):
        """
        Основной метод, вызываемый из process_all.py.
        Параметр threshold не используется (оставлен для совместимости),
        но граф строится на основе совместной встречаемости.
        """
        print("=== Построение графа знаний в Neo4j ===\n")
        self._load_texts()
        concepts_per_doc = self._extract_concepts(top_n=15)
        adj_matrix, global_concepts = self._build_cooccurrence_graph(concepts_per_doc)
        self._cluster_concepts(adj_matrix, n_clusters=5)
        self._save_to_neo4j(global_concepts, adj_matrix,
                            min_weight=1, save_positions=True, clear_first=True)
        self._save_to_json(global_concepts, adj_matrix)
        print("\n=== Готово ===")
        print(f"Итоговая статистика: узлов = {len(global_concepts)}, связей = {np.count_nonzero(adj_matrix) // 2}")

    def close(self):
        """Закрывает соединение с Neo4j."""
        if self.driver:
            self.driver.close()