from jose import jwt
from passlib.context import CryptContext
from datetime import datetime, timedelta
from app.config import settings
from app.models.user import UserCreate, UserLogin, Token

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

class AuthService:
    def __init__(self, postgres_pool, redis_client):
        self.pg = postgres_pool
        self.redis = redis_client
    
    async def register(self, user_data: UserCreate):
        hashed = pwd_context.hash(user_data.password)
        async with self.pg.acquire() as conn:
            user_id = await conn.fetchval("""
                INSERT INTO users (email, hashed_password, full_name)
                VALUES ($1, $2, $3) RETURNING id
            """, user_data.email, hashed, user_data.full_name)
        token = self._create_token(user_id, user_data.email)
        return {"access_token": token, "token_type": "bearer"}
    
    def _create_token(self, user_id, email):
        expire = datetime.utcnow() + timedelta(minutes=settings.access_token_expire_minutes)
        payload = {"sub": str(user_id), "email": email, "exp": expire}
        return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)
    
    # ... метод login, верификация токена