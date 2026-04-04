from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.v1 import auth, graph, progress, recommendations
from app.db.neo4j_client import get_neo4j_driver
from app.db.postgres_client import init_postgres
from app.db.redis_client import init_redis

app = FastAPI(title="Knowledge Forge API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # React-адрес
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
async def startup():
    await init_postgres()
    await init_redis()
    # Neo4j драйвер инициализируется отдельно

app.include_router(auth.router, prefix="/api/v1")
app.include_router(graph.router, prefix="/api/v1")
app.include_router(progress.router, prefix="/api/v1")
app.include_router(recommendations.router, prefix="/api/v1")