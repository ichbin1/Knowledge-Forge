from fastapi import APIRouter, Depends, HTTPException, status
from app.services.auth_service import AuthService
from app.models.user import UserCreate, UserLogin, Token
from app.dependencies import get_current_user

router = APIRouter(prefix="/auth", tags=["auth"])

@router.post("/register", response_model=Token)
async def register(user_data: UserCreate, auth: AuthService = Depends()):
    return await auth.register(user_data)

@router.post("/login", response_model=Token)
async def login(form_data: UserLogin, auth: AuthService = Depends()):
    return await auth.login(form_data)

@router.post("/logout")
async def logout(current_user=Depends(get_current_user)):
    # инвалидация токена в Redis (черный список)
    pass