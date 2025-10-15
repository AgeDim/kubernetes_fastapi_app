from fastapi import FastAPI, HTTPException
import redis
from qdrant_client import QdrantClient
from qdrant_client.http.models import PointStruct

app = FastAPI()

# Константы
COLLECTION_NAME = "test_vectors"

# Клиенты будем инициализировать в отдельной функции
r = None
qdrant = None


def init_clients():
    """Инициализирует соединения с Redis и Qdrant"""
    global r, qdrant
    if r is None:
        r = redis.Redis(host="localhost", port=6379, decode_responses=True)
    if qdrant is None:
        qdrant = QdrantClient(host="localhost", port=6333)
        # создаём коллекцию, если её нет
        try:
            qdrant.get_collection(COLLECTION_NAME)
        except Exception:
            qdrant.recreate_collection(
                collection_name=COLLECTION_NAME,
                vectors_config={"size": 3, "distance": "Cosine"},
            )


@app.on_event("startup")
def on_startup():
    """Автоматически инициализируем клиенты при запуске FastAPI"""
    init_clients()


@app.get("/health")
def health():
    """Проверяем доступность Redis и Qdrant"""
    init_clients()
    health_status = {"redis": False, "qdrant": False}

    try:
        r.set("ping", "pong")
        if r.get("ping") == "pong":
            health_status["redis"] = True
    except Exception:
        pass

    try:
        qdrant.get_collections()
        health_status["qdrant"] = True
    except Exception:
        pass

    if all(health_status.values()):
        return {"status": "ok", **health_status}
    else:
        raise HTTPException(status_code=500, detail=health_status)


@app.get("/cache")
def cache():
    init_clients()
    r.set("test", "hello")
    return {"cache": r.get("test")}


@app.post("/add-vector")
def add_vector(id: int, x: float, y: float, z: float):
    init_clients()
    try:
        point = PointStruct(id=id, vector=[x, y, z], payload={"source": "api"})
        qdrant.upsert(collection_name=COLLECTION_NAME, points=[point])
        return {"status": "ok", "id": id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/search-vector")
def search_vector(x: float, y: float, z: float, limit: int = 3):
    init_clients()
    try:
        results = qdrant.search(
            collection_name=COLLECTION_NAME,
            query_vector=[x, y, z],
            limit=limit,
        )
        # поддерживаем как реальные объекты, так и словари
        serialized = []
        for item in results:
            if hasattr(item, "dict"):
                serialized.append(item.dict())
            else:
                serialized.append(item)
        return {"results": serialized}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))