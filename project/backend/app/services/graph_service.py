class GraphService:
    def __init__(self, neo4j_driver, redis_client):
        self.driver = neo4j_driver
        self.redis = redis_client
    
    async def get_graph(self, limit=200):
        # Пытаемся взять из Redis
        cache_key = f"graph:full:{limit}"
        cached = await self.redis.get(cache_key)
        if cached:
            return json.loads(cached)
        
        # Запрос к Neo4j
        async with self.driver.session() as session:
            # Узлы
            nodes_result = await session.run("""
                MATCH (c:Concept)
                WHERE c.x IS NOT NULL AND c.y IS NOT NULL
                RETURN c.id as id, c.name as label, c.cluster as cluster, 
                       c.x as x, c.y as y
                LIMIT $limit
            """, limit=limit)
            nodes = [dict(record) async for record in nodes_result]
            
            # Связи (только между выбранными узлами)
            node_ids = [n["id"] for n in nodes]
            links_result = await session.run("""
                MATCH (a:Concept)-[r:CO_OCCURS_WITH]->(b:Concept)
                WHERE a.id IN $ids AND b.id IN $ids
                RETURN a.id as source, b.id as target, r.weight as weight
            """, ids=node_ids)
            links = [dict(record) async for record in links_result]
        
        graph_data = {"nodes": nodes, "links": links}
        # Кэшируем на 5 минут
        await self.redis.setex(cache_key, 300, json.dumps(graph_data))
        return graph_data