router = APIRouter(prefix="/recommendations", tags=["recommendations"])

@router.get("/next")
async def get_next_concepts(
    limit: int = 5,
    current_user=Depends(get_current_user),
    rec_service: RecommendationService = Depends()
):
    """
    Возвращает список concept_id, которые стоит изучить дальше.
    Использует коллаборативную фильтрацию + текущий прогресс.
    """
    return await rec_service.recommend_for_user(current_user.id, limit)