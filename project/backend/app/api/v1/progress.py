router = APIRouter(prefix="/progress", tags=["progress"])

@router.get("/")
async def get_user_progress(current_user=Depends(get_current_user), progress_service=Depends()):
    return await progress_service.get_all_progress(current_user.id)

@router.post("/{concept_id}")
async def update_progress(
    concept_id: str,
    status: str,
    score: float = 0,
    current_user=Depends(get_current_user),
    progress_service=Depends()
):
    return await progress_service.update_progress(current_user.id, concept_id, status, score)

@router.post("/interact")
async def log_interaction(
    interaction: InteractionLog,
    current_user=Depends(get_current_user),
    progress_service=Depends()
):
    return await progress_service.log_interaction(current_user.id, interaction)