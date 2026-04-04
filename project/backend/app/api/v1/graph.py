from app.models.progress import InteractionLog, ProgressUpdate

router = APIRouter(prefix="/graph", tags=["graph"])

@router.get("/")
async def get_full_graph(
    limit: int = 200,
    graph_service: GraphService = Depends()
):
    """
    Возвращает { nodes: [{id, label, cluster, x, y}], links: [{source, target, weight}] }
    """
    return await graph_service.get_graph(limit=limit)

@router.get("/node/{node_id}")
async def get_node_details(node_id: str, graph_service: GraphService = Depends()):
    """Детальная информация об узле (описание, связанные материалы)"""
    return await graph_service.get_node_details(node_id)

@router.get("/neighbors/{node_id}")
async def get_neighbors(node_id: str, depth: int = 1, graph_service: GraphService = Depends()):
    """Подграф вокруг узла для интерактивного исследования"""
    return await graph_service.get_neighborhood(node_id, depth)