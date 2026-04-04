class RecommendationService:
    def __init__(self, postgres_pool, neo4j_driver, redis_client):
        self.pg = postgres_pool
        self.neo4j = neo4j_driver
        self.redis = redis_client
    
    async def recommend_for_user(self, user_id: int, limit: int = 5):
        # 1. Пытаемся взять из Redis (вычисляем раз в час)
        cache_key = f"rec:user:{user_id}"
        cached = await self.redis.get(cache_key)
        if cached:
            return json.loads(cached)[:limit]
        
        # 2. Получаем всех пользователей и их оценки (например, score из user_progress)
        async with self.pg.acquire() as conn:
            rows = await conn.fetch("""
                SELECT user_id, concept_id, score
                FROM user_progress
                WHERE score > 0
            """)
        
        # Строим матрицу user -> {concept: score}
        user_vectors = {}
        for row in rows:
            user_vectors.setdefault(row["user_id"], {})[row["concept_id"]] = row["score"]
        
        # Если у текущего пользователя нет оценок — вернуть популярные концепты
        if user_id not in user_vectors:
            return await self._get_popular_concepts(limit)
        
        target_vec = user_vectors[user_id]
        
        # 3. Вычисляем косинусное сходство с каждым другим пользователем
        similarities = []
        for other_id, other_vec in user_vectors.items():
            if other_id == user_id:
                continue
            sim = self._cosine_similarity(target_vec, other_vec)
            if sim > 0.1:
                similarities.append((other_id, sim))
        
        # Сортируем по убыванию сходства
        similarities.sort(key=lambda x: x[1], reverse=True)
        top_similar_users = [uid for uid, _ in similarities[:10]]
        
        # 4. Собираем концепты, которые понравились похожим пользователям, но не оценены текущим
        recommended_concepts = {}
        for other_id in top_similar_users:
            for concept, score in user_vectors[other_id].items():
                if concept not in target_vec and score > 0.5:
                    recommended_concepts[concept] = recommended_concepts.get(concept, 0) + score
        
        # Сортируем по сумме весов
        sorted_concepts = sorted(recommended_concepts.items(), key=lambda x: x[1], reverse=True)
        result = [concept for concept, _ in sorted_concepts[:limit]]
        
        # Кэшируем на 1 час
        await self.redis.setex(cache_key, 3600, json.dumps(result))
        return result
    
    async def _get_popular_concepts(self, limit):
        async with self.pg.acquire() as conn:
            rows = await conn.fetch("""
                SELECT concept_id, COUNT(*) as cnt
                FROM user_progress
                WHERE score > 0.7
                GROUP BY concept_id
                ORDER BY cnt DESC
                LIMIT $1
            """, limit)
            return [row["concept_id"] for row in rows]
    
    def _cosine_similarity(self, vec1, vec2):
        # vec1, vec2 — dict {concept_id: score}
        common = set(vec1.keys()) & set(vec2.keys())
        if not common:
            return 0.0
        dot = sum(vec1[c] * vec2[c] for c in common)
        norm1 = sum(v**2 for v in vec1.values()) ** 0.5
        norm2 = sum(v**2 for v in vec2.values()) ** 0.5
        return dot / (norm1 * norm2) if norm1 and norm2 else 0.0